"""Optional bridge companion. Saving a new rule file is the only activation step."""
import argparse
from contextlib import ExitStack
import json
import hashlib
import os
from pathlib import Path
import stat
import time

from .rules import parse_rules, RuleError
from .__main__ import Observer, acquire_locks, resolve

CONFIG = Path.home() / '.config/snap/trigger-rules.yaml'


def read_config(path):
    try:
        with open(path, 'rb', opener=lambda p, f: os.open(p, f | os.O_NONBLOCK)) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise RuleError('Expected a regular file')
            return stream.read(65537)
    except FileNotFoundError:
        return None


def health(rules, now):
    if not rules:
        return 'manual', 0, 0
    ready = sum(r.active is not None and abs(now - r.stamp) <= max(3_000_000_000, r.age_ns)
                for r in rules)
    if ready < len(rules):
        return 'waiting', len(rules), ready
    if all(r.active for r in rules):
        return 'latched', len(rules), ready
    return 'ready', len(rules), ready


def describe(rule, now):
    state = health([rule], now)[0]
    entry = dict(name=rule.name, topic=rule.topic, diagnostic=rule.diagnostic or '',
                 condition=rule.condition_text, clear=rule.clear_text, samples=rule.limit,
                 state=state, hit_ms=rule.last_hit_ns // 1_000_000 if rule.last_hit_ns else None)
    # Never crop a predicate in the middle and risk changing its meaning.
    if len(json.dumps(entry)) > 1650:
        entry.update(clear='', condition='', abbreviated=True)
        if len(json.dumps(entry)) > 1650:
            entry.update(topic='', diagnostic='')
    return entry


class Listener:
    def __init__(self, runtime, domain, root, owner):
        self.runtime, self.domain, self.root, self.owner = runtime, domain, root, owner
        self.resources = ExitStack()
        self.node = None
        self.rules = []
        self.issue = None
        self.previous = object()
        self.retry = 0
        self.details = None

    def clear(self):
        self.resources.close()
        self.rules = []
        self.node = None
        self.issue = None

    def reload(self, raw):
        if raw == self.previous and (self.issue != 'conflict' or time.monotonic() < self.retry):
            return
        self.previous = raw
        self.clear()
        if raw is None:
            return
        try:
            domain, rules = parse_rules(raw, bridge_domain=self.domain)
            if not rules:
                return
            sources = resolve(rules)
            acquire_locks(self.resources, self.runtime, domain, sources)
            import rclpy
            self.node = rclpy.create_node('snap_yaml_trigger', enable_rosout=False,
                                          start_parameter_services=False)
            self.resources.callback(self.node.destroy_node)
            observer = Observer(self.node, domain, sources, publish=True,
                                bridge_dir=self.root / 'zenoh')
            self.resources.callback(observer.close)
            self.rules = rules
            print(f'Automatic triggers: {len(rules)} rule(s), domain {domain}', flush=True)
        except BlockingIOError:
            self.clear()
            self.issue = 'conflict'
            self.retry = time.monotonic() + 5
        except Exception as exc:
            # A bad topic/type or missing ROS interface must not stop the bridge.
            self.clear()
            self.issue = 'invalid'
            print(f'Automatic triggers disabled: {str(exc)[:240]}', flush=True)

    def tick(self, path):
        try:
            raw = read_config(path)
        except (OSError, RuleError):
            raw = b''
        self.reload(raw)
        now = time.time_ns()
        state, total, ready = health(self.rules, now)
        row = dict(domain=self.domain, owner=self.owner, at=time.monotonic(),
                   state=self.issue or state, total=total, ready=ready)
        # The bridge sends these bounded summaries only on a UI request.
        # No raw YAML, trigger reason templates or sampled messages are exposed.
        if self.rules:
            details = json.dumps([describe(rule, now) for rule in self.rules])
            version = hashlib.sha256(details.encode()).hexdigest()[:24]
            path = self.runtime / 'snap-trigger-details.json'
            if version != self.details or not path.exists():
                tmp = path.with_suffix('.tmp')
                tmp.write_text(details)
                tmp.replace(path)
                self.details = version
            row['rules_version'] = version
        elif self.details:
            (self.runtime / 'snap-trigger-details.json').unlink(missing_ok=True)
            self.details = None
        dest = self.runtime / 'snap-trigger-status.json'
        tmp = dest.with_suffix('.tmp')
        tmp.write_text(json.dumps(row))
        tmp.replace(dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--owner', required=True, type=int)
    args = parser.parse_args()
    os.umask(0o077)
    import rclpy
    from rclpy.executors import ExternalShutdownException
    listener = Listener(Path(os.environ['XDG_RUNTIME_DIR']), int(os.environ['ROS_DOMAIN_ID']),
                        Path(__file__).resolve().parents[1], args.owner)
    rclpy.init(args=[])
    try:
        while rclpy.ok():
            listener.tick(CONFIG)
            end = time.monotonic() + 1
            if listener.node is None:
                time.sleep(1)
            else:
                while time.monotonic() < end and rclpy.ok():
                    rclpy.spin_once(listener.node, timeout_sec=max(0, end - time.monotonic()))
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        listener.clear()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
