import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase, mock

from tools.robot_control_client import trigger_status
from trigger_rules.rules import parse_rules, RuleError
from trigger_rules.service import health, read_config

ROOT = Path(__file__).resolve().parents[1]


class TriggerStatusTests(TestCase):
    def test_runtime_owner_and_freshness(self):
        with TemporaryDirectory() as temp, mock.patch.dict(os.environ, XDG_RUNTIME_DIR=temp):
            path = Path(temp) / 'snap-trigger-status.json'
            self.assertEqual(trigger_status(1, 7)['state'], 'offline')
            for owner, domain, age in [(2, 7, 0), (1, 2, 0), (1, 7, 8), (1, 7, 0)]:
                path.write_text(json.dumps(dict(owner=owner, domain=domain, at=time.monotonic()-age,
                                                state='ready', ready=1, total=1, ignored='x')))
                self.assertEqual(trigger_status(1, 7)['state'], 'offline' if owner != 1 or domain != 7 or age else 'ready')
                self.assertNotIn('ignored', trigger_status(1, 7))

    def test_domain_follows_bridge(self):
        src = read_config(ROOT / 'trigger_rules' / 'arm-collision.yaml')
        for domain in (0, 7, 99):
            actual, rules = parse_rules(src, bridge_domain=domain)
            self.assertEqual(actual, domain)
            self.assertEqual(health(rules, 1), ('waiting', 1, 0))
            self.assertTrue(rules[0].alarm({'fsm_name': 'RobotCollisionStop'}))
            self.assertTrue(rules[0].alarm({'fsm_code': '21'}))
            self.assertTrue(rules[0].alarm({'error_code': '10017'}))
        with self.assertRaises(RuleError):
            parse_rules(b'ros_domain_id: 7\n'+src, bridge_domain=8)

    def test_missing_and_disabled(self):
        with TemporaryDirectory() as temp:
            self.assertIsNone(read_config(Path(temp)/'missing'))
        cfg = (ROOT/'trigger_rules/arm-collision.yaml').read_text().replace('enabled: true','enabled: false')
        self.assertEqual(health(parse_rules(cfg)[1], 0), ('manual', 0, 0))
