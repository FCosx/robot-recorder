"""Exercise the actual shell bootstrap against harmless local fixture helpers."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

BOOTSTRAP = Path(__file__).resolve().parents[1]/'tools/install_robot_bridge.sh'


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        tools = self.root/'tools'; tools.mkdir()
        (tools/'robot_environment.py').write_text('# fixture\n')
        (tools/'bridge_packages.py').write_text('# fixture\n')
        (tools/'robot_network.py').write_text('''import sys,json,os
from pathlib import Path
if '--undo-result' in sys.argv:
 Path(os.environ['CHECK_UNDO']).touch()
else:
 Path(os.environ['CHECK_NETWORK']).write_text(json.dumps(sys.argv[1:]))
 Path(sys.argv[sys.argv.index('--result')+1]).write_text('{"changed":true,"record":"fixture"}')
''')
        (tools/'install_robot_bridge.py').write_text('''import sys,json,os
from pathlib import Path
Path(os.environ['CHECK_INSTALL']).write_text(json.dumps(sys.argv[1:]))
raise SystemExit(int(os.environ.get('CHECK_RC','0')))
''')
        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, *args): pass
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(self.root)))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.env = dict(os.environ, ROBOT_RECORDER_SETUP_SOURCE_URL='http://127.0.0.1:'+str(self.server.server_port),
                        CHECK_UNDO=str(self.root/'undo'), CHECK_NETWORK=str(self.root/'network'),
                        CHECK_INSTALL=str(self.root/'install'), no_proxy='127.0.0.1', NO_PROXY='127.0.0.1')

    def call(self, *args, rc=0):
        result = subprocess.run(['bash', str(BOOTSTRAP), *args], capture_output=True, text=True,
                                env=dict(self.env, CHECK_RC=str(rc)), timeout=10)
        self.assertEqual(result.returncode, rc, result.stderr)
        return json.loads((self.root/'install').read_text())

    def test_bootstrap_downloads_helpers_before_pi_and_forwards_options(self):
        args = self.call('--interface', 'eno1', '--domain', '7', '--install-dir', '/a folder/robot')
        self.assertEqual(args[:2], ['--pi-url', 'http://192.168.1.182:8080'])
        self.assertIn('/a folder/robot', args)
        self.assertNotIn('--interface', args)
        network = json.loads((self.root/'network').read_text())
        self.assertEqual(network[-2:], ['--interface', 'eno1'])
        self.assertFalse((self.root/'undo').exists())

    def test_installer_failure_undoes_network_addition(self):
        self.call(rc=1)
        self.assertTrue((self.root/'undo').exists())

    def test_installed_but_selfcheck_warning_preserves_network(self):
        self.call(rc=2)
        self.assertFalse((self.root/'undo').exists())

    def test_dryrun_is_forwarded_to_both_helpers(self):
        args = self.call('--dry-run')
        self.assertIn('--dry-run', args)
        self.assertIn('--dry-run', json.loads((self.root/'network').read_text()))

    def test_explicit_skip_does_not_call_network_helper(self):
        self.call('--skip-network-setup')
        self.assertFalse((self.root/'network').exists())


if __name__ == '__main__': unittest.main()
