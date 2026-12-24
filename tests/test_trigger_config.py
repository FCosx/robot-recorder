"""Keep both operator guides executable, without ROS or a live robot."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import snap_trigger

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "tools/trigger.example.yaml"


class TriggerGuideTests(unittest.TestCase):
    def test_config_and_wire_format(self):
        cfg = snap_trigger.TriggerMap.load(EXAMPLE)
        self.assertEqual(cfg.message("bench_test", "demo"), "snap|demo|test_event")
        self.assertRegex(cfg.message("joint_3_warning"),
                         r"^snap\|[a-f0-9]{32}\|collision_warning joint=3$")
        with self.assertRaises(snap_trigger.ConfigError):
            cfg.message("unknown")

    def test_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "trigger.yaml"
            file.write_text(EXAMPLE.read_text() + "  bench_test: other\n")
            with self.assertRaises(snap_trigger.ConfigError):
                snap_trigger.TriggerMap.load(file)

    def test_published_examples(self):
        for lang in ("", ".zh-CN"):
            text = (ROOT / f"docs/trigger-integration{lang}.md").read_text()
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "trigger.yaml"
                self.assertIn("trigger-rules.yaml", text)
                self.assertIn("RobotCollisionStop", text)
                text = text.split("<details>", 1)[1]
                file.write_text(re.search(r"```yaml\n(.*?)```", text, re.S).group(1))
                self.assertEqual(snap_trigger.TriggerMap.load(file),
                                 snap_trigger.TriggerMap.load(EXAMPLE))
            env = {}
            with patch.dict(sys.modules, snap_trigger=snap_trigger):
                exec(re.search(r"```python\n(.*?)```", text, re.S).group(1), env)
            node = Mock()
            env["SnapTrigger"] = Mock()
            env["init_snap"](node)
            for active in (True, False, True, True, True, False):
                env["on_joint_warning"](node, active)
            node.snap.send.assert_called_once_with("joint_3_warning")
            env["SnapTrigger"].side_effect = snap_trigger.ConfigError("no file")
            env["init_snap"](node)
            self.assertIsNone(node.snap)
