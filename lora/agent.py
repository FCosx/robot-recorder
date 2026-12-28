"""Pi-side command handler. All recording operations use the local HTTP API."""

import json
import logging
import math
import re
import secrets
import sqlite3
import time
import zlib
from dataclasses import replace
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request as HTTPRequest, build_opener

from hardware_status import cpu_temperature

from .common import SerialLink
from .protocol import (
    SCAN_STATES, ROBOT_DOMAIN, DOMAIN_COMMAND, DOMAIN_STATUS_REQUEST, UPLINK_STATUS_REQUEST, CLOUD_UPLINKS,
    SOURCE_STATUS_REQUEST, TRIGGER_STATUS_REQUEST, source_status, trigger_status,
    V6_STATUS_REQUEST, EXTENDED_STATUS_REQUEST, EVENT_STATUS_REQUEST, event_options, event_status,
    CLOUD_TELEMETRY, CLOUD_PHASES, CLOUD_REACH, CATALOG_REQUEST, CATALOG_RESPONSE, COMMAND_LIFETIME, MAX_PAYLOAD, RESPONSE,
    RECORDING_NAME, SPLIT_LIMITS, STATUS_TELEMETRY, SYNC_RESPONSE, UNKNOWN32, UNKNOWN64, ZERO, Op, Request, Response, Result, State, recording_token, split_limits,
)


LOG = logging.getLogger(__name__)
TOPIC = re.compile(r"/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*\Z")


class APIRejected(Exception):
    pass


class RecorderAPI:
    def __init__(self, base="http://127.0.0.1:8080"):
        parts = urlsplit(base)
        if parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("The Pi agent must use its local recorder API")
        self.base = base.rstrip("/")
        self.opener = build_opener(ProxyHandler({}))

    def request(self, path, body=None, timeout=3):
        data = None if body is None else json.dumps(body).encode()
        request = HTTPRequest(self.base + path, data=data,
                              headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                result = json.load(response)
                if not isinstance(result, dict):
                    raise ValueError("Invalid recorder API response")
                return result
        except HTTPError as error:
            detail = error.read(1024).decode(errors="replace")
            if 400 <= error.code < 500:
                raise APIRejected(f"HTTP {error.code}: {detail}") from error
            raise OSError(f"HTTP {error.code}: {detail}") from error

    def status(self):
        status = self.request("/api/status")
        if status.get("state") not in ("idle", "recording", "stopping"):
            raise ValueError("Unrecognized recorder state")
        return status

    def topics(self):
        return self.request("/api/topics", timeout=20)["topics"]

    def start(self, topics, size=0, duration=0, robot_revision=None):
        size, duration = split_limits(size, duration)
        body = {"topics": topics}
        if robot_revision is not None:
            body["robot_revision"] = robot_revision
        if size or duration:
            body.update(max_bag_size_mib=size, max_bag_duration_seconds=duration)
        return self.request("/api/start", body, timeout=5)

    def event(self, command, body):
        return self.request('/api/event/' + command, body, timeout=12 if command == 'start' else 5)

    def robot_domain(self, domain, revision):
        return self.request("/api/robot-domain", {"domain": domain, "revision": revision}, timeout=5)

    def robot_source(self, slot, revision):
        return self.request("/api/robot-source", {"slot": slot, "revision": revision}, timeout=5)

    def stop(self, name):
        return self.request("/api/stop", {"expected_name": name, "wait": False}, timeout=5)

    def recordings(self, offset):
        return self.request(f"/api/recording-summaries?offset={offset}&all=1", timeout=5)

    def recording_info(self, name):
        if not RECORDING_NAME.fullmatch(name):
            raise ValueError("Invalid recording name")
        return self.request(f"/api/recordings/{name}/info?compact=1", timeout=5)

    def copies(self, names):
        try:
            return self.request('/api/cloud/copies', {'names':names[:256]}, timeout=4)['copies']
        except (OSError, KeyError, ValueError, RuntimeError, APIRejected):
            return {}

    def delete(self, name, confirmed=None):
        if not RECORDING_NAME.fullmatch(name):
            raise ValueError("Invalid recording name")
        return self.request(f"/api/recordings/{name}/delete", {"name": name, "confirmed_copy":confirmed}, timeout=5)

    def cloud(self):
        return self.request('/api/cloud', timeout=3)

    def upload(self, name, reupload=False):
        if not RECORDING_NAME.fullmatch(name):
            raise ValueError('Invalid recording name')
        return self.request(f'/api/recordings/{name}/upload', {'name': name, 'reupload':reupload}, timeout=5)

    def upload_mode(self, mode):
        return self.request('/api/cloud', {'mode': mode}, timeout=3)

    def stop_uploads(self):
        return self.request('/api/cloud/stop', {}, timeout=5)

    def bandwidth(self, action):
        value = self.request('/api/bandwidth', {'action': action}, timeout=3)
        if action == 'sample':
            deadline = time.monotonic()+1.5
            while value.get('state') == 'measuring' and time.monotonic() < deadline:
                time.sleep(.05)
                value = self.request('/api/bandwidth', timeout=1)
        return value


class Journal:
    """Persist the intent BEFORE executing: retries never repeat an API action.

    A crash between writing intent and saving its result has an UNKNOWN outcome.
    It is deliberately not retried against the recorder after a service restart.
    """

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS commands (id INTEGER PRIMARY KEY, body BLOB, result INTEGER)")
        self.db.commit()

    def begin(self, request):
        old = self.db.execute("SELECT body, result FROM commands WHERE id=?", (request.number,)).fetchone()
        if old is not None:
            return Result(old[1]) if bytes(old[0]) == request.payload() else Result.ID_CONFLICT
        highest = self.highest()
        if request.number <= highest:
            return Result.OLD_COMMAND
        self.db.execute("INSERT INTO commands VALUES (?, ?, ?)",
                        (request.number, request.payload(), int(Result.UNKNOWN)))
        self.db.commit()
        return None

    def highest(self):
        return self.db.execute("SELECT MAX(id) FROM commands").fetchone()[0] or 0

    def finish(self, number, result):
        self.db.execute("UPDATE commands SET result=? WHERE id=?", (int(result), number))
        # Bound storage while retaining a high-water command ID and recent replies.
        self.db.execute("DELETE FROM commands WHERE id NOT IN (SELECT id FROM commands ORDER BY id DESC LIMIT 256)")
        self.db.commit()

    def close(self):
        self.db.close()


def unsigned(value, maximum):
    if value is None:
        return maximum
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return maximum
    return min(maximum - 1, int(number))


class Agent:
    def __init__(self, api, journal, clock=time.monotonic, temperature_path=None):
        self.api = api
        self.journal = journal
        self.clock = clock
        self.boot = secrets.token_bytes(8)
        self.temperature_path = Path(temperature_path) if temperature_path is not None else None
        self.catalog = None
        self.catalog_request_id = None
        self.recording_transfers = {}

    def recording_response(self, request):
        if request.op == Op.BANDWIDTH and not self.fresh(request):
            return self.snapshot(request, Result.EXPIRED)
        if len(request.data) < CATALOG_REQUEST.size:
            return self.snapshot(request, Result.INVALID_RECORDING)
        revision, offset = CATALOG_REQUEST.unpack(request.data[:CATALOG_REQUEST.size])
        selector = request.data[CATALOG_REQUEST.size:]
        cached = self.recording_transfers.get(request.op)
        if revision == ZERO and offset == 0:
            if cached is None or cached["request_id"] != request.number:
                if request.op == Op.BANDWIDTH:
                    if not self.fresh(request) or len(selector) != 9 or selector[0] not in (0, 1, 2):
                        return self.snapshot(request, Result.EXPIRED)
                    enabled = bool(selector[0])
                    if enabled and (self.catalog is None or selector[1:] != self.catalog['revision']):
                        return self.snapshot(request, Result.CATALOG_CHANGED)
                    sample = self.api.bandwidth('sample' if selector[0] == 2 else 'status')
                    rates = sample.get('topics', {})
                    value = {'r': [None if rates.get(name, {}).get('bytes_per_second') is None else
                                    int(round(rates[name]['bytes_per_second']))
                                    for name in self.catalog['topics']] if enabled else [],
                             't': sample.get('measured_at'),
                             'e': sample.get('state') == 'measuring' if enabled else False,
                             's': sample.get('state', 'idle'), 'x': sample.get('error')}
                elif request.op == Op.CLOUD_STATE:
                    listed = self.recording_transfers.get(Op.RECORDINGS)
                    if listed is None or selector != listed['revision']:
                        return self.snapshot(request, Result.INVALID_RECORDING)
                    cloud = self.api.cloud()
                    uploads = cloud.get('uploads', {})
                    value = {'u': [CLOUD_PHASES.index(uploads[row[0]]['state']) if row[0] in uploads else -1
                                   for row in listed['value']['r']], 'v': cloud.get('revision', 0)}
                elif request.op == Op.RECORDINGS:
                    if len(selector) != 2:
                        return self.snapshot(request, Result.INVALID_RECORDING)
                    page = self.api.recordings(int.from_bytes(selector, "big"))
                    rows = [row for row in page["recordings"] if RECORDING_NAME.fullmatch(row["name"])]
                    value = {"r": [[row["name"], row["bytes"], row["started_at"], row["duration_seconds"],
                                     row["total_messages"]] for row in rows],
                             "h": {row["name"]: row["health"] for row in rows if row.get("health")},
                             "u": [(row.get("upload") or {}).get("state") for row in rows],
                             "t": page["total"], "n": page["next_offset"]}
                    names = [row['name'] for row in rows if (row.get('upload') or {}).get('state') == 'uploaded']
                    if names and hasattr(self.api, 'copies'):
                        copies = self.api.copies(names)
                        value['c'] = [copies.get(row['name']) for row in rows]
                elif selector.startswith(b'?'):
                    name = selector[1:].decode('ascii')
                    if not RECORDING_NAME.fullmatch(name):
                        return self.snapshot(request, Result.INVALID_RECORDING)
                    value = {'copy': self.api.copies([name]).get(name, 'unknown')}
                else:
                    name = selector.decode("ascii")
                    if not RECORDING_NAME.fullmatch(name):
                        return self.snapshot(request, Result.INVALID_RECORDING)
                    info = self.api.recording_info(name)
                    value = {"s": info["bag_size_bytes"], "d": info["duration_seconds"], "m": info["total_messages"],
                             "h": info.get("health"), "u": info.get("upload"),
                             "topics": [[topic["name"], topic["messages"], topic["type"]] for topic in info["topics"]]}
                raw = json.dumps(value, separators=(",", ":")).encode()
                packed = zlib.compress(raw)
                if len(raw) > 30000 or len(packed) > 30000:
                    return self.snapshot(request, Result.TOO_LARGE)
                cached = {"request_id": request.number, "revision": secrets.token_bytes(8),
                          "selector": selector, "packed": packed, "value": value, "created": self.clock()}
                self.recording_transfers[request.op] = cached
        if (cached is None or cached["selector"] != selector or revision not in (ZERO, cached["revision"])
                or self.clock() - cached["created"] > 3600 or offset >= len(cached["packed"])):
            return self.snapshot(request, Result.INVALID_RECORDING)
        response = self.snapshot(request, Result.OK)
        room = MAX_PAYLOAD - RESPONSE.size - 1 - len(response.name.encode("ascii")[:48]) - CATALOG_RESPONSE.size
        return replace(response, data=CATALOG_RESPONSE.pack(cached["revision"], offset, len(cached["packed"]))
                       + cached["packed"][offset:offset + room])

    def discover(self):
        topics = list(dict.fromkeys(item["name"] for item in self.api.topics()))
        if len(topics) > 100:
            return Result.TOO_MANY_TOPICS, []
        if any(not isinstance(name, str) or len(name) > 255 or not TOPIC.fullmatch(name) for name in topics):
            return Result.INVALID_TOPICS, []
        return Result.OK, topics

    def topics_response(self, request):
        current = self.api.status().get('robot_domain') or {}
        if current.get('selection_required'):
            self.catalog = self.catalog_request_id = None
            return self.snapshot(request, Result.BUSY)
        if self.catalog and (self.catalog.get('robot_revision') != current.get('revision') or current.get('pending') is not None):
            self.catalog = None
            self.catalog_request_id = None
        if len(request.data) != CATALOG_REQUEST.size:
            return self.snapshot(request, Result.INVALID_TOPICS)
        revision, offset = CATALOG_REQUEST.unpack(request.data)
        if revision == ZERO and offset == 0:
            if self.catalog_request_id != request.number or self.catalog is None:
                robot = self.api.status().get("robot_domain") or {}
                result, topics = self.discover()
                if robot.get("revision") != (self.api.status().get("robot_domain") or {}).get("revision") or robot.get("pending") is not None:
                    return self.snapshot(request, Result.CATALOG_CHANGED)
                if result != Result.OK:
                    return self.snapshot(request, result)
                packed = zlib.compress(json.dumps(topics, separators=(",", ":")).encode())
                self.catalog = {"revision": secrets.token_bytes(8), "topics": topics,
                                "packed": packed, "created": self.clock(), "robot_revision": robot.get("revision")}
                self.catalog_request_id = request.number
        elif self.catalog is None or revision != self.catalog["revision"]:
            return self.snapshot(request, Result.CATALOG_CHANGED)
        packed = self.catalog["packed"]
        if offset >= len(packed):
            return self.snapshot(request, Result.INVALID_TOPICS)
        response = self.snapshot(request, Result.OK)
        room = MAX_PAYLOAD - RESPONSE.size - 1 - len(response.name.encode("ascii")[:48]) - CATALOG_RESPONSE.size
        data = CATALOG_RESPONSE.pack(self.catalog["revision"], offset, len(packed)) + packed[offset:offset + room]
        return replace(response, data=data)

    def fresh(self, request):
        return request.boot == self.boot and 0 <= int(self.clock()) - request.tick <= COMMAND_LIFETIME

    def execute(self, request):
        if not self.fresh(request):
            return Result.EXPIRED
        status = self.api.status()
        if request.op in (Op.START, Op.START_SELECTED, Op.EVENT_START):
            size, duration = 0, 0
            if status["state"] == "stopping":
                return Result.BUSY
            if status["state"] != "idle":
                return Result.ALREADY_RECORDING
            robot = status.get("robot_domain") or {}
            if robot.get("selection_required") or robot.get("switching") or robot.get("pending") is not None:
                return Result.BUSY
            if status.get("robot_ready") is False:
                return Result.DOMAIN_UNAVAILABLE
            if not status.get("can_start", False):
                return Result.LOW_STORAGE
            if request.recording != recording_token(status.get("name")):
                return Result.CHANGED_RECORDING
            if request.op in (Op.START_SELECTED, Op.EVENT_START):
                if request.op == Op.EVENT_START:
                    if not status.get('event_available'):
                        return Result.EVENT_UNAVAILABLE
                    if len(request.data) != 24 or request.data[-1] > 1:
                        return Result.EVENT_INVALID
                    before, after, merge = request.data[21], request.data[22], bool(request.data[23])
                    try:
                        event_options(before, after, merge)
                    except ValueError:
                        return Result.EVENT_INVALID
                    if status.get('event_retry_blocked') or (before >= 10 and status.get('event_retry_blocked_10s')):
                        return Result.EVENT_LIMIT
                elif len(request.data) not in (21, 21 + SPLIT_LIMITS.size):
                    return Result.INVALID_SPLIT
                if (self.catalog is None
                        or request.data[:8] != self.catalog["revision"]
                        or self.clock() - self.catalog["created"] > 3600
                        or self.catalog.get("robot_revision") != (status.get("robot_domain") or {}).get("revision")):
                    return Result.CATALOG_CHANGED
                if request.op == Op.START_SELECTED and len(request.data) > 21:
                    try:
                        size, duration = split_limits(*SPLIT_LIMITS.unpack(request.data[21:]))
                    except ValueError:
                        return Result.INVALID_SPLIT
                mask = int.from_bytes(request.data[8:21], "big")
                if mask == 0 or mask >> len(self.catalog["topics"]):
                    return Result.INVALID_TOPICS
                topics = [name for index, name in enumerate(self.catalog["topics"]) if mask & (1 << index)]
            else:
                result, topics = self.discover()
                if result != Result.OK:
                    return result
            if not topics:
                return Result.NO_TOPICS
            # Topic discovery can take seconds; never execute a now-expired Start.
            if not self.fresh(request):
                return Result.EXPIRED
            robot_revision = (status.get("robot_domain") or {}).get("revision")
            if request.op == Op.EVENT_START:
                if any(t.startswith('/snap/event_recorder/') for t in topics):
                    return Result.INVALID_TOPICS
                self.api.event('start', dict(topics=topics, robot_revision=robot_revision,
                                             before=before, after=after, merge=merge))
            elif robot_revision is not None:
                self.api.start(topics, size, duration, robot_revision=robot_revision)
            elif size or duration:
                self.api.start(topics, size, duration)
            else:
                self.api.start(topics)
        elif request.op == Op.ROBOT_SOURCE:
            if status['state'] != 'idle':
                return Result.BUSY
            if len(request.data) != DOMAIN_COMMAND.size:
                return Result.CATALOG_CHANGED
            slot, revision = DOMAIN_COMMAND.unpack(request.data)
            state = status.get('robot_domain') or {}
            if revision != state.get('revision') or slot not in [r['slot'] for r in state.get('sources', [])]:
                return Result.CATALOG_CHANGED
            try:
                self.api.robot_source(slot, revision)
            except APIRejected:
                return Result.CATALOG_CHANGED
            self.catalog = None
        elif request.op == Op.ROBOT_DOMAIN:
            if status['state'] != 'idle':
                return Result.BUSY
            if len(request.data) != DOMAIN_COMMAND.size:
                return Result.DOMAIN_UNAVAILABLE
            domain, revision = DOMAIN_COMMAND.unpack(request.data)
            try:
                self.api.robot_domain(domain, revision)
            except APIRejected:
                return Result.DOMAIN_UNAVAILABLE
        elif request.op in (Op.EVENT_TRIGGER, Op.EVENT_STOP):
            # Bind to the session the operator saw, then let the recorder
            # atomically check that session again under its recording lock.
            event = status.get('event') or {}
            token = event.get('session')
            if (not token or status.get('state') != 'recording' or event.get('closing')
                    or status.get('name') != 'event-monitor-' + token
                    or request.recording != recording_token(status['name'])):
                return Result.EVENT_CHANGED
            if request.op == Op.EVENT_TRIGGER:
                # Never reinterpret an old Extend click as a new event.
                extend = request.data == bytes((1,))
                if (request.data not in (bytes((0,)), bytes((1,))) or not status.get('robot_ready')
                        or event.get('state') != ('CAPTURING' if extend else 'READY')
                        or (extend and not event.get('merge'))):
                    return Result.EVENT_CHANGED
            elif request.data:
                return Result.EVENT_INVALID
            if not self.fresh(request):
                return Result.EXPIRED
            self.api.event('stop' if request.op == Op.EVENT_STOP else 'trigger', {'session': token})
        elif request.op == Op.STOP:
            if status.get('event'):
                return Result.CHANGED_RECORDING
            if status["state"] == "idle":
                return Result.ALREADY_IDLE
            if request.recording != recording_token(status.get("name")):
                return Result.CHANGED_RECORDING
            if status["state"] == "stopping":
                return Result.BUSY
            if not self.fresh(request):
                return Result.EXPIRED
            self.api.stop(status["name"])
        elif request.op == Op.UPLOAD_MODE:
            if request.data not in (b'\x00', b'\x01'):
                return Result.INVALID_RECORDING
            self.api.upload_mode('automatic' if request.data == b'\x01' else 'manual')
        elif request.op == Op.UPLOAD_STOP:
            if request.data:
                return Result.INVALID_RECORDING
            self.api.stop_uploads()
        elif request.op in (Op.DELETE, Op.UPLOAD):
            if request.op == Op.DELETE and status["state"] != "idle":
                return Result.BUSY
            cached = self.recording_transfers.get(Op.RECORDINGS)
            flag = request.data[16:]
            allowed = (b'', b'A', b'!') if request.op == Op.DELETE else (b'', b'R')
            if (len(request.data) < 16 or flag not in allowed or cached is None or request.data[:8] != cached["revision"]
                    or self.clock() - cached["created"] > 3600):
                return Result.INVALID_RECORDING
            name = next((row[0] for row in cached["value"]["r"] if recording_token(row[0]) == request.data[8:16]), None)
            if name is None or not self.fresh(request):
                return Result.INVALID_RECORDING
            if request.op == Op.UPLOAD:
                if flag:
                    self.api.upload(name, reupload=True)
                else:
                    self.api.upload(name)
            elif flag:
                self.api.delete(name, confirmed='available' if flag == b'A' else 'risk')
            else:
                self.api.delete(name)
        return Result.ACCEPTED

    def snapshot(self, request, result):
        try:
            status = self.api.status()
            state = {"idle": State.IDLE, "recording": State.RECORDING, "stopping": State.STOPPING}[status["state"]]
            if state == State.RECORDING and status.get("elapsed_seconds") is None:
                state = State.STARTING
        except Exception:
            status = {}
            state = State.UNAVAILABLE
        flags = 16 | 32 | 64 | 128 | int(bool(status.get("storage_warning"))) | (int(bool(status.get("can_start"))) << 1)
        health = status.get("last_result") or {}
        flags |= int(health.get("state") == "warning") << 2
        flags |= int(health.get("state") == "error") << 3
        try:
            value = status.get("temperature_c")
            value = value if value is not None else cpu_temperature(self.temperature_path)
            temperature = int(round(value * 10)) if value is not None else 32767
            if not -32768 <= temperature < 32767:
                temperature = 32767
        except (OSError, ValueError):
            temperature = 32767
        elapsed = status.get("elapsed_seconds")
        segments = status.get("segment_count")
        link = {'connected': 1, 'lost': 2}.get(status.get('robot_link'), 0)
        interruptions = status.get('robot_link_interruptions', 0)
        if type(interruptions) is int and interruptions > 0:
            link |= 4
        segment_data = STATUS_TELEMETRY.pack(segments if type(segments) is int and 0 <= segments < 65535 else 65535, link) if request.op == Op.STATUS else b""
        cloud = status.get('cloud')
        if request.op == Op.STATUS and isinstance(cloud, dict):
            uplink = cloud.get('uplink') if request.data in (UPLINK_STATUS_REQUEST, SOURCE_STATUS_REQUEST, TRIGGER_STATUS_REQUEST, EVENT_STATUS_REQUEST, V6_STATUS_REQUEST, EXTENDED_STATUS_REQUEST) else None
            path_bits = CLOUD_UPLINKS.index(uplink) << 3 if uplink in CLOUD_UPLINKS else 0
            segment_data += CLOUD_TELEMETRY.pack(int(bool(cloud.get('configured'))) | (int(cloud.get('mode') == 'automatic') << 1)
                            | (int(bool(cloud.get('queued'))) << 2) | path_bits,
                            CLOUD_REACH.index(cloud.get('reachable', 'unknown')),
                            CLOUD_PHASES.index(cloud.get('state', 'idle')),
                            min(100, max(0, int(cloud.get('progress', 0)))), recording_token(cloud.get('name')), cloud.get('revision', 0))
        if request.op == Op.STATUS and request.data in (DOMAIN_STATUS_REQUEST, UPLINK_STATUS_REQUEST, SOURCE_STATUS_REQUEST, TRIGGER_STATUS_REQUEST, EVENT_STATUS_REQUEST, V6_STATUS_REQUEST, EXTENDED_STATUS_REQUEST) and isinstance(status.get('robot_domain'), dict):
            domain = status['robot_domain']
            if not isinstance(cloud, dict):
                segment_data += CLOUD_TELEMETRY.pack(0, 3, 0, 0, ZERO, 0)
            flags_domain = int(bool(domain.get('connected'))) | (int(bool(domain.get('registered'))) << 1) | (int(bool(domain.get('error'))) << 2) | (int(bool(domain.get('bridge_running'))) << 3)
            segment_data += ROBOT_DOMAIN.pack(domain.get('domain', 0), domain['pending'] if domain.get('pending') is not None else 255, domain.get('revision', 0), flags_domain)
            if request.data in (SOURCE_STATUS_REQUEST, TRIGGER_STATUS_REQUEST, EVENT_STATUS_REQUEST, V6_STATUS_REQUEST, EXTENDED_STATUS_REQUEST):
                room = MAX_PAYLOAD - RESPONSE.size - 1 - min(48, len(status.get('name') or '')) - len(segment_data)
                if request.data in (EVENT_STATUS_REQUEST, V6_STATUS_REQUEST, EXTENDED_STATUS_REQUEST):
                    segment_data += event_status(status, room, 'v6' if request.data == V6_STATUS_REQUEST else request.data == EXTENDED_STATUS_REQUEST)
                elif request.data == TRIGGER_STATUS_REQUEST:
                    segment_data += trigger_status(domain, status.get('event'), room)
                else:
                    segment_data += source_status(domain, room)
        return Response(
            request.op, request.number, result, state, flags,
            unsigned(None if elapsed is None else elapsed * 1000, UNKNOWN32),
            unsigned(status.get("bag_bytes"), UNKNOWN64),
            unsigned(status.get("free_bytes"), UNKNOWN64),
            unsigned(status.get("total_bytes"), UNKNOWN64),
            temperature, min(65535, len(status.get("topics", []))),
            recording_token(status.get("name")), self.boot, int(self.clock()),
            status.get("name") or "",
            data=segment_data,
        )

    def handle(self, request):
        if request.op == Op.SYNC:
            if len(request.data) != 16:
                return self.snapshot(request, Result.INVALID_TOPICS)
            response = self.snapshot(request, Result.OK)
            return replace(response, data=SYNC_RESPONSE.pack(request.data, self.journal.highest()))
        if request.op == Op.DOMAIN_SCAN:
            if len(request.data) not in (4, 12) or not self.fresh(request):
                return self.snapshot(request, Result.DOMAIN_UNAVAILABLE)
            try:
                scan = self.api.request('/api/robot-domain/scan', {
                    'revision': int.from_bytes(request.data[:4], 'big'),
                    'id': request.data[4:].hex() or None})
                data = bytes([SCAN_STATES.index(scan['state'])]) + bytes.fromhex(scan['id'])
                if len(data) != 9 or len(scan['domains']) > 16:
                    raise ValueError('Invalid scan reply')
                return replace(self.snapshot(request, Result.OK), data=data + bytes(scan['domains']))
            except Exception:
                return self.snapshot(request, Result.DOMAIN_UNAVAILABLE)
        if request.op == Op.TOPICS:
            try:
                return self.topics_response(request)
            except Exception:
                LOG.exception("Topic discovery failed")
                return self.snapshot(request, Result.API_ERROR)
        if request.op in (Op.RECORDINGS, Op.BAG_INFO, Op.BANDWIDTH, Op.CLOUD_STATE):
            try:
                return self.recording_response(request)
            except APIRejected:
                return self.snapshot(request, Result.BUSY if request.op == Op.BANDWIDTH else Result.NOT_FOUND)
            except Exception:
                LOG.exception("Recording metadata failed")
                return self.snapshot(request, Result.API_ERROR)
        result = Result.OK
        if request.op != Op.STATUS:
            result = self.journal.begin(request)
            if result is None:
                try:
                    result = self.execute(request)
                except APIRejected as error:
                    LOG.warning("Recorder rejected command %s: %s", request.number, error)
                    result = Result.API_ERROR
                except Exception:
                    LOG.exception("Uncertain outcome for command %s", request.number)
                    result = Result.UNKNOWN
                self.journal.finish(request.number, result)
                LOG.info("Command %s %s: %s", request.number, request.op.name, result.name)
        return self.snapshot(request, result)


def run_agent(config, key, state_file, port):
    journal = Journal(state_file)
    agent = Agent(RecorderAPI(config.get("api_url", "http://127.0.0.1:8080")), journal)
    link = SerialLink(port)
    LOG.info("Pi LoRa agent on %s; commands do not stop recording when radio contact is lost", port)
    try:
        while True:
            try:
                for frame in link.read():
                    try:
                        request = Request.decode(frame, key)
                    except ValueError:
                        continue
                    response = agent.handle(request)
                    # Give the half-duplex radio time to finish its receive phase.
                    time.sleep(0.3)
                    link.send(response.encode(key))
            except Exception as error:
                # Reopen after USB unplug/replug without changing recorder state.
                LOG.warning("Serial link unavailable: %s", error)
                link.close()
                time.sleep(3)
    finally:
        link.close()
        journal.close()
