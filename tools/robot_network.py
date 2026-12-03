#!/usr/bin/env python3
"""Add only an optional recorder IPv4 address; preserve the robot network.

No DHCP, gateway, DNS, connection-method, default-route or Wi-Fi changes. An
existing working direct Ethernet connection is a no-op. New addresses require
NetworkManager, an active physical Ethernet profile, and an ARP conflict probe.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

MARKER = 'robot-recorder-secondary-ip-v1'
STATE = Path('/var/lib/robot-recorder/network')


def run(args, check=True):
    return subprocess.run(args, capture_output=True, text=True, check=check, timeout=15)


def ip_json(*args):
    return json.loads(run(['ip', '-j', '-4', *args]).stdout)


def target(value):
    u = urlsplit(value)
    if (u.scheme != 'http' or not u.hostname or not u.port or u.username or u.password
            or u.path not in ('', '/') or u.query or u.fragment):
        raise ValueError('Use --pi-url http://PI_WIRED_IP:8080')
    address = ipaddress.IPv4Address(u.hostname)
    if not address.is_private or address.is_loopback or address.is_link_local:
        raise ValueError('Recorder network setup requires a private wired IPv4 address')
    return str(address)


def status(url):
    with build_opener(ProxyHandler({})).open(url.rstrip('/') + '/api/status', timeout=4) as response:
        value = json.load(response)
    if 'domain_id' not in value or value.get('state') not in ('idle', 'recording', 'starting', 'stopping', 'finalizing', 'error'):
        raise ValueError('This address did not return a recorder status')
    return value


def ethernet_devices(sysroot=Path('/sys/class/net')):
    devices = []
    for p in sysroot.iterdir():
        if not (p/'device').exists() or (p/'wireless').exists():
            continue
        try:
            if (p/'type').read_text().strip() == '1' and (p/'carrier').read_text().strip() == '1':
                devices.append(p.name)
        except OSError:
            pass
    return sorted(devices)


def snapshot(interface):
    if not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,15}', interface):
        raise ValueError('Invalid Ethernet interface')
    uuid = run(['nmcli', '-g', 'GENERAL.CON-UUID', 'device', 'show', interface]).stdout.strip()
    if not re.fullmatch(r'[a-fA-F0-9-]{36}', uuid):
        raise ValueError('An active NetworkManager Ethernet connection is required; no settings changed')
    profile = run(['nmcli', '-m', 'multiline', '-f', 'connection,802-3-ethernet,ipv4,ipv6',
                   'connection', 'show', 'uuid', uuid]).stdout
    method = run(['nmcli', '-g', 'ipv4.method', 'connection', 'show', 'uuid', uuid]).stdout.strip()
    if method not in ('auto', 'manual'):
        raise ValueError('Only existing manual/DHCP Ethernet profiles are supported; no settings changed')
    return {'interface': interface, 'uuid': uuid, 'profile': profile,
            'addresses': ip_json('address', 'show', 'dev', interface),
            'routes': ip_json('route', 'show', 'table', 'all'),
            'dns_gateway': run(['nmcli', '-f', 'IP4.DNS,IP4.GATEWAY,IP6.DNS,IP6.GATEWAY',
                                'device', 'show', interface]).stdout}


def addresses(value):
    return {f"{a['local']}/{a['prefixlen']}" for device in value['addresses']
            for a in device.get('addr_info', []) if a['family'] == 'inet'}


def profile_without_addresses(text):
    return '\n'.join(line for line in text.splitlines()
                     if not line.startswith('ipv4.addresses:'))


def default_routes(value):
    return sorted(json.dumps(x, sort_keys=True) for x in value['routes'] if x.get('dst') == 'default')


def stable_snapshot(value):
    # DHCP lease lifetime counters naturally decrease while sudo is waiting.
    return {'uuid': value['uuid'], 'profile': value['profile'],
            'addresses': sorted(addresses(value)), 'dns_gateway': value['dns_gateway'],
            'routes': [{k: v for k, v in r.items() if k != 'expires'} for r in value['routes']]}


def ensure_nonoverlapping(network, routes):
    for route in routes:
        dst = route.get('dst', 'default')
        if dst == 'default':
            continue
        existing = ipaddress.ip_network(dst, strict=False)
        if network.overlaps(existing):
            raise ValueError(f'Recorder subnet overlaps existing route {dst} on {route.get("dev", "another interface")}; '
                             'ask the maintainer to choose a non-overlapping bundle subnet')


def arp_owners(interface, address, seconds=0.8):
    """RFC5227-style probes; no IP address or controller connection required."""
    link = json.loads(run(['ip', '-j', 'link', 'show', 'dev', interface]).stdout)[0]
    mac = bytes.fromhex(link['address'].replace(':', ''))
    wanted = socket.inet_aton(address)
    packet = b'\xff'*6 + mac + b'\x08\x06' + struct.pack('!HHBBH', 1, 0x0800, 6, 4, 1)
    packet += mac + b'\0'*4 + b'\0'*6 + wanted
    owners = set()
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0806)) as sock:
        sock.bind((interface, 0))
        sock.settimeout(0.1)
        end = time.monotonic() + seconds
        next_send = 0
        while time.monotonic() < end:
            now = time.monotonic()
            if now >= next_send:
                sock.send(packet)
                next_send = now + 0.25
            try:
                data = sock.recv(2048)
            except socket.timeout:
                continue
            if len(data) < 42 or data[12:20] != b'\x08\x06\x00\x01\x08\x00\x06\x04':
                continue
            sender, sender_ip, target_ip = data[22:28], data[28:32], data[38:42]
            if sender == mac:
                continue
            if sender_ip == wanted or (sender_ip == b'\0'*4 and target_ip == wanted):
                owners.add(sender.hex(':'))
    return owners


def candidate_addresses(network, host, interface):
    # This bootstrap is for a maintained /24 bundle. Never invent a prefix
    # for an unknown site; custom prefixes are explicit and bounded below.
    pool = [str(network.network_address + n) for n in range(50, min(100, network.num_addresses-1))
            if str(network.network_address + n) != host]
    offset = int(hashlib.sha256(interface.encode()).hexdigest()[:8], 16) % len(pool)
    return pool[offset:] + pool[:offset]


def plan(pi_url, interface=None, prefix=24):
    host = target(pi_url)
    devices = ethernet_devices()
    if interface and interface not in devices:
        raise ValueError('Selected interface is not a connected physical Ethernet port')
    try:
        route = ip_json('route', 'get', host)[0]
    except subprocess.CalledProcessError:
        route = {}  # A sensor-only network may have no default route at all.
    if route.get('dev') in devices and not route.get('gateway') and (not interface or route['dev'] == interface):
        # If the correct local route exists, an offline Pi is not a reason to
        # change any network settings. Report the original connectivity error.
        status(pi_url)
        return {'changed': False, 'interface': route['dev'], 'pi_url': pi_url, 'reason': 'Direct Ethernet already works'}
    if not interface:
        if len(devices) != 1:
            raise ValueError('Choose the port connected to the robot switch with --interface IFACE; '
                             'multiple or no connected Ethernet ports found')
        interface = devices[0]
    network = ipaddress.ip_network(f'{host}/{prefix}', strict=False)
    if prefix not in (24, 25, 26):
        raise ValueError('Automatic secondary addressing supports explicit /24–/26 recorder subnets only')
    before = snapshot(interface)
    ensure_nonoverlapping(network, before['routes'])
    return {'changed': True, 'interface': interface, 'pi_url': pi_url,
            'network': str(network), 'before': before}


def rollback(record_path):
    path = Path(record_path).resolve()
    if path.parent != STATE.resolve() or path.is_symlink():
        raise ValueError('Rollback must use an installer-owned network record')
    record = json.loads(path.read_text())
    if record.get('managed_by') != MARKER or not record.get('added_address'):
        raise ValueError('Not an installer-owned network record')
    interface, uuid, address = record['interface'], record['uuid'], record['added_address']
    current = snapshot(interface)
    if current['uuid'] != uuid:
        raise ValueError('Active connection changed; refusing to modify a different profile')
    # Remove only the addition. Never restore the whole saved profile over
    # settings the user may have changed since setup.
    if address in addresses(current):
        run(['ip', '-4', 'address', 'del', address, 'dev', interface])
    run(['nmcli', 'connection', 'modify', 'uuid', uuid, '-ipv4.addresses', address])
    record['rolled_back_at'] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(record, indent=2)+'\n')


def apply(value):
    fresh = plan(value['pi_url'], value['interface'], ipaddress.ip_network(value['network']).prefixlen)
    if not fresh['changed']:
        return fresh
    if stable_snapshot(fresh['before']) != stable_snapshot(value['before']):
        raise ValueError('Network changed during preparation; rerun setup')
    interface, before = value['interface'], value['before']
    host = target(value['pi_url'])
    owners = arp_owners(interface, host)
    if len(owners) != 1:
        raise ValueError('Pi wired address is absent or conflicting on this switch; check bundle power/cable/address')
    network = ipaddress.ip_network(value['network'])
    chosen = next((ip for ip in candidate_addresses(network, host, interface)
                   if not arp_owners(interface, ip)), None)
    if chosen is None:
        raise ValueError('No conflict-free recorder address found; no settings changed')
    address = f'{chosen}/{network.prefixlen}'
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = STATE / (before['uuid']+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
    record = {'managed_by': MARKER, 'interface': interface, 'uuid': before['uuid'],
              'added_address': address, 'pi_url': value['pi_url'], 'before': before}
    path.write_text(json.dumps(record, indent=2)+'\n')
    path.chmod(0o600)
    profile_added = live_added = False
    try:
        # Modifying the saved profile does not reactivate it. Apply only our
        # new live address via ip, preserving even external/runtime aliases.
        run(['nmcli', 'connection', 'modify', 'uuid', before['uuid'], '+ipv4.addresses', address])
        profile_added = True
        run(['ip', '-4', 'address', 'add', address, 'dev', interface])
        live_added = True
        after = snapshot(interface)
        if (addresses(after) != addresses(before) | {address}
                or after['uuid'] != before['uuid']
                or profile_without_addresses(after['profile']) != profile_without_addresses(before['profile'])
                or after['dns_gateway'] != before['dns_gateway'] or default_routes(after) != default_routes(before)):
            raise ValueError('Network preservation check failed')
        route = ip_json('route', 'get', host)[0]
        if route.get('dev') != interface or route.get('gateway'):
            raise ValueError('Pi route did not become direct Ethernet')
        current = status(value['pi_url'])
        if current['state'] != 'idle':
            raise ValueError('Stop recording before setting up a new robot bridge')
        record['verified'] = True
        path.write_text(json.dumps(record, indent=2)+'\n')
    except BaseException:
        if live_added:
            run(['ip', '-4', 'address', 'del', address, 'dev', interface], check=False)
        if profile_added:
            run(['nmcli', 'connection', 'modify', 'uuid', before['uuid'], '-ipv4.addresses', address], check=False)
        record['failed'] = True
        path.write_text(json.dumps(record, indent=2)+'\n')
        raise
    return {'changed': True, 'interface': interface, 'added_address': address,
            'pi_url': value['pi_url'], 'record': str(path)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pi-url', default='http://192.168.1.182:8080')
    p.add_argument('--interface')
    p.add_argument('--recorder-prefix', type=int, default=24)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--check-only', action='store_true')
    p.add_argument('--result', type=Path)
    p.add_argument('--apply', help=argparse.SUPPRESS)
    p.add_argument('--undo', help='Remove only a previously added recorder address (requires sudo)')
    p.add_argument('--undo-result', type=Path, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.apply or a.undo:
        if os.geteuid() != 0:
            raise ValueError('Network apply/undo requires administrator access')
        if a.undo:
            rollback(a.undo)
            return
        print(json.dumps(apply(json.loads(a.apply))), flush=True)
        return
    if a.undo_result:
        result = json.loads(a.undo_result.read_text())
        if result.get('record'):
            subprocess.run(['sudo', sys.executable, '-B', __file__, '--undo', result['record']], check=True)
        return
    value = plan(a.pi_url, a.interface, a.recorder_prefix)
    if value['changed'] and a.check_only:
        raise ValueError('A recorder address is needed; rerun normal setup. Check-only changed nothing')
    if value['changed'] and not a.dry_run:
        print('Adding one conflict-checked recorder address; existing robot addresses, gateway and DNS stay in place.', flush=True)
        result = subprocess.run(['sudo', sys.executable, '-B', __file__, '--apply', json.dumps(value)],
                                capture_output=False, stdout=subprocess.PIPE, text=True, check=True)
        value = json.loads(result.stdout)
    if a.result:
        a.result.write_text(json.dumps(value, indent=2)+'\n')
    if value.get('record'):
        print(f"Recorder address {value['added_address']} added on {value['interface']}. "
              f"Original settings preserved; rollback record: {value['record']}", flush=True)
    elif a.dry_run and value['changed']:
        print(f"Would add a conflict-checked secondary address on {value['interface']} ({value['network']}); no settings changed.", flush=True)
    else:
        print(value['reason']+'; network settings unchanged.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'Network setup: {error}', file=sys.stderr)
        sys.exit(1)
