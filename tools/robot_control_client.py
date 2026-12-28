"""Source bridge manager's authenticated outbound HTTP channel to the Pi."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import time
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import HTTPError


def atomic_json(path, value):
    temporary = path.with_name(path.name + '.tmp')
    with open(temporary, 'w', opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def post(url, body, key=None, timeout=3):
    headers = {'Content-Type': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    opener = build_opener(ProxyHandler({}))
    if 'clock' in body and 'claim' not in body:
        # Do not charge local HTTP/TLS context setup time to the network.
        body['clock']['tx'] = time.time_ns()
    request = Request(url, data=json.dumps(body).encode(), headers=headers)
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def register(root, pi_url, domain):
    path = root / 'zenoh/robot-control.json'
    if path.exists():
        credentials = json.loads(path.read_text())
    else:
        credentials = {'id': secrets.token_hex(16), 'key': secrets.token_hex(32)}
        atomic_json(path, credentials)
    post(pi_url.rstrip('/') + '/api/robot-control/register',
         dict(credentials, domain=domain, label=socket.gethostname()))
    return path


def stop_child(child):
    if child is None:
        return
    # The launcher has its own session, so only this managed bridge/helper group
    # is terminated. No robot publishers or unrelated ROS processes are touched.
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=5)


def set_domain(settings_path, settings, domain, result=None):
    if type(domain) is not int or not 0 <= domain <= 232:
        raise ValueError('Invalid Robot ROS domain')
    # This one atomic file is canonical. On reboot the bridge config is always
    # regenerated from it, including after a crash between the two file writes.
    updated = dict(settings, version=2, domain=domain)
    if result is not None:
        updated['control_result'] = result
    atomic_json(settings_path, updated)
    config = Path(updated['config'])
    value = json.loads(config.read_text())
    value['plugins']['ros2dds']['domain'] = domain
    atomic_json(config, value)
    return updated


def trigger_status(owner, domain):
    # Atomic snapshots in the same user runtime directory. No YAML or ROS work
    # in the heartbeat loop. Ignore stale data from an earlier launcher.
    try:
        path = Path(os.environ['XDG_RUNTIME_DIR']) / 'snap-trigger-status.json'
        with path.open('rb') as stream:
            row = json.loads(stream.read(1024))
        if (row['owner'] == owner and row['domain'] == domain
                and 0 <= time.monotonic() - row['at'] <= 4):
            info = {key: row[key] for key in ('state', 'total', 'ready')}
            if isinstance(row.get('rules_version'), str):
                info['rules_version'] = row['rules_version']
            return info
    except (KeyError, TypeError, ValueError, OSError):
        pass
    return {'state': 'offline'}


def requested_rules(version):
    try:
        path = Path(os.environ['XDG_RUNTIME_DIR']) / 'snap-trigger-details.json'
        with path.open('rb') as stream:
            raw = stream.read(55001)
        if len(raw) <= 55000 and hashlib.sha256(raw).hexdigest()[:24] == version:
            return json.loads(raw)
    except (KeyError, ValueError, OSError):
        pass
    return None


class PublisherScan:
    """One short-lived graph helper per request, never block bridge heartbeats."""
    def __init__(self):
        self.child = self.token = self.result = None

    def cancel(self):
        if self.child is not None:
            if self.child.poll() is None:
                self.child.kill()
            self.child.wait()
        self.child = self.token = self.result = None

    def update(self, token, settings):
        if not token:
            self.cancel()
            return
        if token == self.token:
            return
        self.cancel()
        self.token = token
        self.result = {'id': token}
        root = Path(settings['root'])
        distro = settings['ros_distro']
        if distro not in ('humble', 'jazzy'):
            return
        env = dict(os.environ, RMW_IMPLEMENTATION='rmw_cyclonedds_cpp',
                   ROS_AUTOMATIC_DISCOVERY_RANGE='SUBNET', OPENBLAS_NUM_THREADS='1')
        env.pop('ROS_LOCALHOST_ONLY', None)
        profile = root / 'zenoh/source-cyclonedds.xml'
        if profile.is_file():
            env.setdefault('CYCLONEDDS_URI', profile.as_uri())
        try:
            self.child = subprocess.Popen([
                '/bin/bash', '-c', 'source "$1" >/dev/null && exec python3 -B "$2" --scan-publishers "$3"',
                'scan', f'/opt/ros/{distro}/setup.bash', str(root / 'tools/robot_environment.py'),
                str(settings['domain'])], stdout=subprocess.PIPE, env=env)
            self.deadline = time.monotonic() + 7
        except OSError:
            pass  # Report an error for this token and leave the managed bridge alone.

    def poll(self):
        child = self.child
        if child is not None:
            if child.poll() is None:
                if time.monotonic() < self.deadline:
                    return None
                child.kill()
            output, _ = child.communicate()
            self.child = None
            if child.returncode == 0:
                try:
                    data = json.loads(output.splitlines()[-1])
                    self.result.update(domains=data['domains'], partial=bool(data.get('partial')))
                except (IndexError, ValueError, KeyError, TypeError):
                    pass
        return self.result


def run_manager(settings_path, launch, wired_route):
    settings = json.loads(settings_path.read_text())
    credentials = json.loads((Path(settings['root']) / 'zenoh/robot-control.json').read_text())
    child = None
    stopping = False
    def stop(_signal, _frame):
        nonlocal stopping
        stopping = True
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, stop)
    settings = set_domain(settings_path, settings, settings['domain'])
    scan = PublisherScan()
    need_rules = None
    next_start = 0
    # Get the Pi's selection before opening the first Zenoh connection.
    authorized = False
    waiting = False
    last_error = 0
    clock_sample = None
    try:
        while not stopping:
            from urllib.parse import urlsplit
            if child is None or child.poll() is not None:
                if child is not None:
                    stop_child(child)
                    child = None
                if authorized and time.monotonic() >= next_start and wired_route(urlsplit(settings['pi_url']).hostname):
                    child = launch(settings)
                    next_start = time.monotonic() + 3
            body = {'id': credentials['id'], 'domain': settings['domain'],
                    'standby': True, 'scan_v': 1, 'scan_result': scan.poll(),
                    'running': child is not None and child.poll() is None,
                    'result': settings.get('control_result')}
            if body['running']:
                body['trigger'] = trigger_status(child.pid, settings['domain'])
                if need_rules and need_rules == body['trigger'].get('rules_version'):
                    body['rule_details'] = requested_rules(need_rules)
                need_rules = None
            try:
                if not authorized and not wired_route(urlsplit(settings['pi_url']).hostname):
                    time.sleep(1)
                    continue
                # Return receive/send wall times on the next normal heartbeat.
                # This bridge never sets the robot clock or touches its NTP policy.
                body['clock_v'] = 1
                if clock_sample:
                    body['clock'] = dict(clock_sample, tx=time.time_ns())
                    clock_sample = None
                response = post(settings['pi_url'] + '/api/robot-control/exchange', body, credentials['key'], timeout=1.5)
                received = time.time_ns()
                nonce = response.get('clock_nonce')
                if isinstance(nonce, str) and len(nonce) == 24:
                    clock_sample = dict(nonce=nonce, rx=received)
                authorized = not response.get('standby', False)
                need_rules = response.get('read_rules') if authorized else None
                scan.update(response.get('scan_id') if authorized else None, settings)
                if not authorized:
                    stop_child(child)
                    child = None
                    if not waiting:
                        print('Paired, waiting for selection on the recorder.', flush=True)
                elif waiting:
                    print('Selected by recorder.', flush=True)
                waiting = not authorized
                command = response.get('command') if authorized else None
                if command and command['id'] != (settings.get('control_result') or {}).get('id'):
                    claim = post(settings['pi_url'] + '/api/robot-control/exchange',
                                 dict(body, claim=command['id']), credentials['key'])
                    if (claim.get('command') or {}).get('phase') == 'applying':
                        previous = command['previous']
                        stop_child(child)
                        child = None
                        try:
                            settings = set_domain(settings_path, settings, command['domain'])
                            child = launch(settings)
                            deadline = time.monotonic() + 2
                            while not stopping and time.monotonic() < deadline and child.poll() is None:
                                time.sleep(.1)
                            if stopping:
                                break  # Saved target + pending Pi transaction resume on restart.
                            if child.poll() is not None:
                                raise OSError('Bridge could not start in the selected domain')
                            settings['control_result'] = {'id': command['id'], 'ok': True}
                            atomic_json(settings_path, settings)
                            print(f"Robot ROS domain {settings['domain']} applied and saved.", flush=True)
                        except (OSError, ValueError, subprocess.SubprocessError) as error:
                            stop_child(child)
                            child = None
                            settings = set_domain(settings_path, settings, previous,
                                                  {'id': command['id'], 'ok': False})
                            child = launch(settings)
                            print(f'Domain change rolled back: {error}', flush=True)
            except HTTPError as error:
                if error.code == 403:
                    # A replaced robot must not continue feeding the recorder.
                    stop_child(child)
                    child = None
                    authorized = False
                if time.monotonic() - last_error > 30:
                    print(f'Recorder management HTTP {error.code}; retrying.', flush=True)
                    last_error = time.monotonic()
            except (OSError, ValueError) as error:
                if time.monotonic() - last_error > 30:
                    print(f'Recorder management unavailable: {type(error).__name__}; retrying.', flush=True)
                    last_error = time.monotonic()
            for _ in range(10):
                if stopping:
                    break
                time.sleep(.1)
    finally:
        scan.cancel()
        stop_child(child)
