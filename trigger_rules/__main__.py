"""Robot-side observer. No publication unless --publish is explicitly selected."""
import argparse
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import re
import time

from .rules import require
from tools.snap_trigger import TriggerMap, TOPIC, ReceiptTracker


def validate_fields(rule, message):
    """Check static ROS member names and indexes. Diagnostic keys are runtime data."""
    if rule.diagnostic:
        return
    from rosidl_runtime_py.utilities import get_message
    for path in rule.paths:
        kind = rule.kind
        for step in path:
            if isinstance(step, int):
                seq = re.fullmatch(r'(?:bounded_)?sequence<([^,>]+)(?:,\s*(\d+))?>', kind)
                array = re.fullmatch(r'(.+)\[(\d+)\]',kind)
                match = seq or array
                require(match and (not match[2] or step < int(match[2])), f"Invalid array index in {path}")
                kind = match[1]
            else:
                require('/' in kind and '<' not in kind and '[' not in kind, f"Not a message in {path}")
                cls = message if kind == rule.kind else get_message(kind)
                members = cls.get_fields_and_field_types()
                require(step in members, f"Unknown field {step} in {kind}")
                kind = members[step]
        require('/' not in kind and '[' not in kind and 'sequence<' not in kind, f"Use a scalar field in {path}")


def resolve(rules):
    from rosidl_runtime_py import get_message_interfaces
    from rosidl_runtime_py.utilities import get_message
    installed = get_message_interfaces()
    sources = {}
    for rule in rules:
        package, name = rule.kind.split('/', 1)
        require(name in installed.get(package, ()), f"Missing interface {rule.kind}")
        cls = get_message(rule.kind)
        validate_fields(rule, cls)
        sources.setdefault(rule.topic, (cls, []))[1].append(rule)
    return sources


class Observer:
    def __init__(self, node, domain, sources, *, publish=False, bridge_dir='~/robot-recorder/zenoh'):
        from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
        from std_msgs.msg import String
        require(node.context.get_domain_id()==domain, "Domain mismatch")
        require(node.resolve_topic_name(TOPIC)==TOPIC, "Unexpected SNAP topic remap")
        self.domain, self.node, self.msg = domain, node, String
        self.receipts = None
        self.publisher = None
        self.sent = 0
        self.last_id = None
        if publish:
            self.publisher = node.create_publisher(String, TOPIC, QoSProfile(
                depth=10, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE))
            self.receipts = ReceiptTracker(domain, node.get_logger(), bridge_dir)
        self.subs = []
        try:
            for topic, (cls, rules) in sources.items():
                reliability = (ReliabilityPolicy.RELIABLE if rules[0].reliability == 'reliable'
                               else ReliabilityPolicy.BEST_EFFORT)
                qos = QoSProfile(depth=10, reliability=reliability, durability=DurabilityPolicy.VOLATILE)
                self.subs.append(node.create_subscription(cls, topic, self.handler(rules), qos))
        except Exception:
            self.close()
            raise

    def handler(self, rules):
        def sample(msg):
            now = time.time_ns()
            for rule in rules:
                try:
                    event = rule.observe(msg, now)
                    if not event:
                        continue
                    if self.publisher is None:
                        print("Dry run", event, flush=True)
                        continue
                    # Reuse SNAP v1 framing, UUID generation, and async receipts.
                    wire = TriggerMap(self.domain, {event.rule:event.reason}).message(event.rule)
                    self.publisher.publish(self.msg(data=wire))
                    self.last_id = wire.split('|',2)[1]
                    self.sent += 1
                    self.receipts.track(self.last_id)
                    print("Sent", self.last_id, event, flush=True)
                except (ValueError,RuntimeError) as exc:
                    print(f"{rule.name}: {exc}", flush=True)
        return sample

    def close(self):
        for sub in self.subs:
            self.node.destroy_subscription(sub)
        self.subs.clear()
        if self.publisher is not None:
            self.node.destroy_publisher(self.publisher)
            self.publisher = None
        if self.receipts is not None:
            self.receipts.close()


def acquire_locks(stack, runtime, domain, sources):
    """Prevent two publishers and coexist safely with the original arm watcher's lock."""
    names = [f'snap-rules-{domain}.lock']
    if '/arm/robot_status' in sources:
        names.append('snap-arm-collision.lock')
    for name in names:
        handle = stack.enter_context((runtime / name).open('a'))
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--publish', action='store_true', help='Send real SNAP triggers on new alarms')
    mode.add_argument('--check', action='store_true', help='Validate only. Do not start ROS discovery.')
    args = parser.parse_args()
    try:
        from .rules import parse_rules
        with args.config.expanduser().open('rb') as stream:
            domain, rules = parse_rules(stream.read(65537), default_domain=int(os.environ.get('ROS_DOMAIN_ID', '0')))
        sources = resolve(rules)
        print(f"ROS domain {domain}, {len(rules)} active rule(s), {len(sources)} source(s)", flush=True)
        if args.check or not sources:
            return
        configured = os.environ.get('ROS_DOMAIN_ID')
        require(configured is None or int(configured)==domain, 'ROS_DOMAIN_ID differs from YAML')
    except (ImportError, ValueError, OSError) as exc:
        parser.error(str(exc))
    import rclpy
    from rclpy.executors import ExternalShutdownException
    with ExitStack() as stack:
        if args.publish:
            try:
                acquire_locks(stack, Path(os.environ['XDG_RUNTIME_DIR']), domain, sources)
            except BlockingIOError:
                parser.error("A trigger publisher already owns the domain or the arm watcher lock")
            except (OSError, KeyError) as exc:
                parser.error(f"Cannot lock the publishing session: {exc}")
        run(rclpy, domain, sources, args.publish, ExternalShutdownException)


def run(rclpy, domain, sources, publish, shutdown_error):
    print("Publishing to "+TOPIC if publish else "Dry run. No triggers will be sent.", flush=True)
    os.environ['ROS_DOMAIN_ID'] = str(domain)
    rclpy.init(args=[])
    node = rclpy.create_node('snap_yaml_observer',enable_rosout=False,start_parameter_services=False)
    observer = None
    try:
        observer = Observer(node,domain,sources,publish=publish)
        rclpy.spin(node)
    except (KeyboardInterrupt, shutdown_error):
        pass
    finally:
        if observer is not None:
            observer.close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__=='__main__':
    main()
