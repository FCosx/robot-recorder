"""Preserve sensor networks; never operate the test host's network."""
import copy
import ipaddress
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from tools import robot_network as net

URL = 'http://192.168.1.182:8080'
UUID = 'b3bfc3c0-634e-400a-b038-4ba16c28f1a4'


def initial():
    return {'interface': 'eno1', 'uuid': UUID,
            'profile': 'connection.id: robot\nipv4.method: manual\nipv4.addresses: 192.168.0.11/24\nipv4.dns: 192.168.3.1\n',
            # Deliberately include an address that is not in the saved profile.
            'addresses': [{'addr_info': [{'family': 'inet', 'local': '192.168.0.11', 'prefixlen': 24},
                                       {'family': 'inet', 'local': '192.168.11.70', 'prefixlen': 24}]}],
            'routes': [{'dst': 'default', 'gateway': '192.168.3.1', 'dev': 'wlan0'},
                       {'dst': '192.168.0.0/24', 'dev': 'eno1'}, {'dst': '192.168.11.0/24', 'dev': 'eno1'}],
            'dns_gateway': 'IP4.DNS: 192.168.3.1\nIP4.GATEWAY: --\n'}


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.before = initial()
        self.current = copy.deepcopy(self.before)
        self.value = {'changed': True, 'interface': 'eno1', 'pi_url': URL,
                      'network': '192.168.1.0/24', 'before': copy.deepcopy(self.before)}
        self.commands = []
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def command(self, args, check=True):
        self.commands.append(args)
        if args[0] == 'nmcli':
            address = args[-1]
            if args[-2] == '+ipv4.addresses':
                self.current['profile'] = self.before['profile'].replace('192.168.0.11/24', '192.168.0.11/24, '+address)
            else:
                self.current['profile'] = self.before['profile']
        elif args[3] == 'add':
            ip = ipaddress.ip_interface(args[4])
            self.current['addresses'][0]['addr_info'].append({'family': 'inet', 'local': str(ip.ip), 'prefixlen': ip.network.prefixlen})
        elif args[3] == 'del':
            ip = str(ipaddress.ip_interface(args[4]).ip)
            self.current['addresses'][0]['addr_info'] = [a for a in self.current['addresses'][0]['addr_info'] if a['local'] != ip]
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, 0, stdout='', stderr='')

    def apply(self, status=None, owners=None, command=None, fresh=None):
        with patch.object(net, 'STATE', Path(self.temp.name)), \
             patch.object(net, 'plan', return_value=copy.deepcopy(fresh or self.value)), \
             patch.object(net, 'snapshot', side_effect=lambda _: copy.deepcopy(self.current)), \
             patch.object(net, 'arp_owners', side_effect=owners or (lambda interface, ip: {'aa:bb:cc:dd:ee:ff'} if ip == '192.168.1.182' else set())), \
             patch.object(net, 'run', side_effect=command or self.command), \
             patch.object(net, 'ip_json', return_value=[{'dev': 'eno1', 'prefsrc': '192.168.1.50'}]), \
             patch.object(net, 'status', side_effect=status, return_value={'state': 'idle', 'domain_id': 1}):
            return net.apply(copy.deepcopy(self.value))

    def test_adds_only_secondary_address_without_reapply_or_connection_cycle(self):
        result = self.apply()
        self.assertEqual(net.addresses(self.current), net.addresses(self.before) | {result['added_address']})
        self.assertEqual(net.default_routes(self.current), net.default_routes(self.before))
        self.assertEqual(self.current['dns_gateway'], self.before['dns_gateway'])
        self.assertEqual(net.profile_without_addresses(self.current['profile']), net.profile_without_addresses(self.before['profile']))
        self.assertEqual(len(self.commands), 2)
        self.assertFalse(any('reapply' in c or 'down' in c or 'up' in c for c in self.commands))
        record = json.loads(Path(result['record']).read_text())
        self.assertTrue(record['verified'])
        self.assertEqual(Path(result['record']).stat().st_mode & 0o777, 0o600)

    def test_offline_or_conflicting_pi_aborts_before_writes(self):
        for owners in (set(), {'aa', 'bb'}):
            with self.subTest(owners=owners), self.assertRaisesRegex(ValueError, 'absent or conflicting'):
                self.apply(owners=lambda *args: owners)
        self.assertFalse(self.commands)

    def test_occupied_candidate_is_skipped(self):
        first = net.candidate_addresses(ipaddress.ip_network('192.168.1.0/24'), '192.168.1.182', 'eno1')[0]
        result = self.apply(owners=lambda interface, ip: {'occupied'} if ip in ('192.168.1.182', first) else set())
        self.assertNotEqual(result['added_address'], first+'/24')

    def test_no_free_address_aborts_before_profile_write(self):
        with self.assertRaisesRegex(ValueError, 'No conflict-free'):
            self.apply(owners=lambda *args: {'occupied'})
        self.assertFalse(self.commands)

    def test_recording_or_http_failure_rolls_back_own_addition(self):
        for failure in (None, OSError('HTTP unavailable')):
            self.current = copy.deepcopy(self.before)
            self.commands.clear()
            if failure is None:
                def busy(url): return {'state': 'recording'}
                side_effect = busy
            else:
                side_effect = failure
            with self.subTest(failure=failure), self.assertRaises((ValueError, OSError)):
                self.apply(status=side_effect)
            self.assertEqual(self.current, self.before)
            self.assertEqual(self.commands[-1][-2], '-ipv4.addresses')

    def test_profile_write_is_undone_when_live_add_fails(self):
        def command(args, check=True):
            if args[:4] == ['ip', '-4', 'address', 'add']:
                raise OSError('Cannot apply address')
            return self.command(args, check)
        with self.assertRaises(OSError):
            self.apply(command=command)
        self.assertEqual(self.current, self.before)

    def test_runtime_network_change_during_sudo_cancels(self):
        changed = copy.deepcopy(self.value)
        changed['before']['dns_gateway'] = 'new DNS'
        with self.assertRaisesRegex(ValueError, 'changed during preparation'):
            self.apply(fresh=changed)
        self.assertFalse(self.commands)

    def test_preservation_violation_triggers_rollback(self):
        def command(args, check=True):
            result = self.command(args, check)
            if args[:4] == ['ip', '-4', 'address', 'add']:
                self.current['dns_gateway'] = 'externally changed DNS'
            return result
        with self.assertRaisesRegex(ValueError, 'preservation check failed'):
            self.apply(command=command)
        # Preserve external changes, remove only the owned recorder address.
        self.assertEqual(net.addresses(self.current), net.addresses(self.before))
        self.assertEqual(self.current['dns_gateway'], 'externally changed DNS')

    def test_undo_removes_only_owned_address_preserving_later_user_edits(self):
        result = self.apply()
        self.current['dns_gateway'] = 'user changed DNS later'
        with patch.object(net, 'STATE', Path(self.temp.name)), \
             patch.object(net, 'snapshot', return_value=copy.deepcopy(self.current)), \
             patch.object(net, 'run', side_effect=self.command):
            net.rollback(result['record'])
        self.assertEqual(net.addresses(self.current), net.addresses(self.before))
        self.assertEqual(self.current['dns_gateway'], 'user changed DNS later')


class PlanningTests(unittest.TestCase):
    def test_sensor_only_network_without_default_route_can_be_prepared(self):
        with patch.object(net, 'ethernet_devices', return_value=['eno1']), \
             patch.object(net, 'ip_json', side_effect=subprocess.CalledProcessError(2, ['ip'])), \
             patch.object(net, 'snapshot', return_value=initial()):
            self.assertTrue(net.plan(URL)['changed'])

    def test_existing_direct_connection_is_noop_without_nm_or_sudo(self):
        with patch.object(net, 'ethernet_devices', return_value=['eno1']), \
             patch.object(net, 'ip_json', return_value=[{'dev': 'eno1'}]), \
             patch.object(net, 'status', return_value={'state': 'recording'}), \
             patch.object(net, 'snapshot') as snapshot:
            self.assertFalse(net.plan(URL)['changed'])
            snapshot.assert_not_called()

    def test_existing_direct_but_unreachable_pi_does_not_readdress_robot(self):
        with patch.object(net, 'ethernet_devices', return_value=['eno1']), \
             patch.object(net, 'ip_json', return_value=[{'dev': 'eno1'}]), \
             patch.object(net, 'status', side_effect=OSError('Pi offline')), \
             patch.object(net, 'snapshot') as snapshot:
            with self.assertRaises(OSError): net.plan(URL)
            snapshot.assert_not_called()

    def test_ambiguous_ports_require_explicit_interface(self):
        with patch.object(net, 'ethernet_devices', return_value=['eno1', 'eno2']), \
             patch.object(net, 'ip_json', return_value=[{'dev': 'wlan0', 'gateway': '192.168.3.1'}]):
            with self.assertRaisesRegex(ValueError, '--interface'): net.plan(URL)

    def test_wifi_or_virtual_port_cannot_be_selected(self):
        with patch.object(net, 'ethernet_devices', return_value=['eno1']):
            with self.assertRaisesRegex(ValueError, 'physical Ethernet'): net.plan(URL, 'wlan0')

    def test_conflicting_wifi_or_vpn_route_is_not_overridden(self):
        for dst in ('192.168.1.0/24', '192.168.0.0/16', '192.168.1.182/32'):
            with self.subTest(dst=dst), self.assertRaisesRegex(ValueError, 'overlaps existing route'):
                net.ensure_nonoverlapping(ipaddress.ip_network('192.168.1.0/24'), [{'dst': dst, 'dev': 'tun0'}])

    def test_default_routes_do_not_count_as_subnet_collision(self):
        net.ensure_nonoverlapping(ipaddress.ip_network('192.168.1.0/24'), initial()['routes'])

    def test_dhcp_lifetime_counters_do_not_trigger_false_change(self):
        a, b = initial(), initial()
        a['addresses'][0]['addr_info'][0]['valid_life_time'] = 600
        b['addresses'][0]['addr_info'][0]['valid_life_time'] = 599
        self.assertEqual(net.stable_snapshot(a), net.stable_snapshot(b))

    def test_invalid_target_is_rejected(self):
        for value in ('https://192.168.1.182', 'http://127.0.0.1:8080', 'http://user:pass@192.168.1.182:8080'):
            with self.subTest(value=value), self.assertRaises(ValueError): net.target(value)


if __name__ == '__main__': unittest.main()
