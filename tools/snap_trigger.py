"""Standalone robot-side example. The CLI only checks the file or previews a message."""
import argparse
import http.client
import json
import threading
import time
from urllib.parse import urlsplit
from dataclasses import dataclass
from pathlib import Path
import re
from uuid import uuid4

import yaml

DEFAULT_FILE = Path("~/.config/snap/trigger.yaml")
TOPIC = "/snap/event_recorder/trigger"
PROFILE = "snap"


class ConfigError(ValueError):
    pass


class _Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ConfigError(f"Duplicate YAML key near line {node.start_mark.line + 1}")
        return result


def _message(reason, request_id):
    if not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id):
        raise ConfigError("Use a request ID of 1–128 letters, digits, underscores or hyphens")
    if request_id.startswith("ui_"):
        raise ConfigError("The ui_ prefix is reserved")
    if not isinstance(reason, str) or not reason.strip() or "|" in reason or not reason.isprintable():
        raise ConfigError("Use a nonempty single-line event reason without pipes or control characters")
    data = f"{PROFILE}|{request_id}|{reason}"
    if len(data.encode("utf-8")) > 4096:
        raise ConfigError("Trigger exceeds 4096 UTF-8 bytes")
    return data


@dataclass(frozen=True)
class TriggerMap:
    domain: int
    events: dict

    @classmethod
    def load(cls, path=DEFAULT_FILE):
        path = Path(path).expanduser()
        try:
            cfg = yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader)
        except (OSError, UnicodeError, yaml.YAMLError, ConfigError) as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        keys = {"version", "ros_domain_id", "topic", "profile", "events"}
        if not isinstance(cfg, dict) or set(cfg) != keys:
            raise ConfigError("Expected exactly version, ros_domain_id, topic, profile, events")
        if type(cfg["version"]) is not int or cfg["version"] != 1:
            raise ConfigError("Expected version 1")
        domain = cfg["ros_domain_id"]
        if type(domain) is not int or not 0 <= domain <= 232:
            raise ConfigError("ros_domain_id must be an integer from 0 to 232")
        if cfg["topic"] != TOPIC or cfg["profile"] != PROFILE:
            raise ConfigError(f"This SNAP version requires topic {TOPIC} and profile {PROFILE}")
        events = cfg["events"]
        if not isinstance(events, dict) or not events:
            raise ConfigError("events must map at least one event key to a reason")
        for name, reason in events.items():
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
                raise ConfigError("Invalid event key. Use a letter followed by letters, digits, _ or -")
            _message(reason, "0" * 32)
        return cls(domain, events)

    def message(self, event, request_id=None):
        if event not in self.events:
            raise ConfigError(f"Unknown event {event!r}")
        return _message(self.events[event], uuid4().hex if request_id is None else request_id)


class ReceiptTracker:
    """Bounded, asynchronous reconciliation over the paired bridge's control URL."""

    FINAL = frozenset(('saved', 'partial', 'unverified', 'failed', 'rejected'))
    TIMEOUT = 2.0
    RETAIN = 360.0

    def __init__(self, domain, logger, bridge_dir):
        self.domain = domain
        self.logger = logger
        self.bridge = Path(bridge_dir).expanduser()
        self.rows = {}
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.worker = None

    def track(self, uid):
        with self.lock:
            # A retry with the same ID must not erase the original receipt.
            old = self.rows.get(uid)
            if old and old[1]['state'] not in ('rejected', 'unconfirmed'):
                return
            self.rows.pop(uid, None)
            self.rows[uid] = (time.monotonic(), dict(id=uid, state='pending'))
            if len(self.rows) > 256:
                terminal = next((k for k,(_,r) in self.rows.items() if r['state'] in self.FINAL), None)
                del self.rows[terminal or next(iter(self.rows))]
            if self.worker is None:
                self.worker = threading.Thread(target=self._run, daemon=True, name='snap-receipts')
                self.worker.start()
        self.wake.set()

    def status(self, uid):
        with self.lock:
            return self.rows[uid][1].copy() if uid in self.rows else None

    def close(self):
        self.stop.set()
        self.wake.set()
        if self.worker:
            self.worker.join(timeout=1.5)

    def _query(self, ids, overdue):
        # Reuse the local pairing. Never follow redirects, use a proxy, or retransmit a trigger.
        settings = json.loads((self.bridge/'robot-service.json').read_text())
        identity = json.loads((self.bridge/'robot-control.json').read_text())
        url = urlsplit(settings['pi_url'])
        if (settings['domain'] != self.domain or url.scheme not in ('http','https')
                or not url.hostname or url.username or url.password or url.path not in ('','/')):
            raise ValueError('Bridge configuration mismatch')
        connect = http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection
        conn = connect(url.hostname, url.port, timeout=.8)
        try:
            body = dict(id=identity['id'], domain=self.domain, requests=ids, overdue=overdue)
            conn.request('POST', '/api/robot-control/trigger-status', json.dumps(body),
                         {'Content-Type':'application/json', 'Authorization':'Bearer '+identity['key']})
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError('Receipt lookup unavailable')
            return json.loads(response.read(65536))['receipts']
        finally:
            conn.close()

    def _poll(self):
        now = time.monotonic()
        with self.lock:
            items = [(k, t) for k,(t,row) in self.rows.items()
                     if row['state'] not in self.FINAL and
                     (row['state'] != 'unconfirmed' or now-t < self.RETAIN)]
        for offset in range(0, len(items), 32):
            if self.stop.is_set():
                return False
            batch = items[offset:offset+32]
            ids = [k for k,_ in batch]
            overdue = [k for k,t in batch if now-t >= self.TIMEOUT]
            try:
                results = {r['id']:r for r in self._query(ids, overdue)
                           if isinstance(r, dict) and r['id'] in ids and
                           r['state'] in self.FINAL.union(('received','pending','unconfirmed'))}
            except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                results = {}
            for uid, started in batch:
                with self.lock:
                    if uid not in self.rows or self.rows[uid][0] != started:
                        continue
                    old = self.rows[uid][1]
                    new = results.get(uid)
                    if not new or new['state'] in ('pending','unconfirmed'):
                        if uid not in overdue or old['state']=='received' and now-started < self.RETAIN:
                            continue
                        new = dict(id=uid,state='unconfirmed')
                    elif new['state']=='received' and now-started >= self.RETAIN:
                        new = dict(id=uid,state='unconfirmed')
                    if old == new:
                        continue
                    self.rows[uid] = (started, new)
                detail = new.get('recording') or new.get('action') or ''
                message = f"SNAP trigger {uid} {new['state']} {detail}".strip()
                # rclpy binds the severity to each source line. Never let a
                # logger failure interrupt future receipts or affect publishing.
                try:
                    if new['state'] in ('received','saved'):
                        self.logger.info(message)
                    else:
                        self.logger.warning(message)
                except Exception:
                    pass
        return bool(items)

    def _run(self):
        while not self.stop.is_set():
            self.wake.clear()
            if self._poll():
                self.stop.wait(.5)
            else:
                self.wake.wait()


class SnapTrigger:
    """Create once on a running ROS node. Only send() publishes anything."""

    def __init__(self, node, path=DEFAULT_FILE, *, bridge_dir='~/robot-recorder/zenoh'):
        from std_msgs.msg import String
        from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy

        self.config = TriggerMap.load(path)
        domain = node.context.get_domain_id()
        if domain != self.config.domain:
            raise ConfigError(f"ROS node domain {domain} differs from configured {self.config.domain}")
        if node.resolve_topic_name(TOPIC) != TOPIC:
            raise ConfigError(f"ROS remapping changes the SNAP topic {TOPIC}")
        self.receipts = ReceiptTracker(domain, node.get_logger(), bridge_dir)
        self._type = String
        self._pub = node.create_publisher(String, TOPIC, QoSProfile(
            depth=10, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE))

    def send(self, event, request_id=None):
        """Call once for a newly observed event. The returned ID is not an acknowledgement."""
        data = self.config.message(event, request_id)
        self._pub.publish(self._type(data=data))
        uid = data.split("|", 2)[1]
        self.receipts.track(uid)
        return uid

    def status(self, request_id):
        """Return the latest receipt without network I/O or a wait in the callback."""
        return self.receipts.status(request_id)

    def close(self):
        self.receipts.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--preview", metavar="EVENT")
    args = parser.parse_args()
    try:
        config = TriggerMap.load(args.config)
        if args.preview is None:
            print(f"File OK · robot domain {config.domain} · {', '.join(config.events)}")
        else:
            print("Preview only ·", config.message(args.preview))
    except ConfigError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
