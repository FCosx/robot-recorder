"""Standalone ROS Jazzy tests. No discovery, network or controller needed."""
import copy
from contextlib import ExitStack
import fcntl
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import yaml

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool

from .rules import RuleError, load, parse_rules
from .__main__ import acquire_locks, resolve

HERE = Path(__file__).parent
ARM = HERE / "arm-collision.yaml"
BASE = HERE / "mobile-base.yaml"


def config(data):
    return parse_rules(yaml.safe_dump(data))[1]


def status(t, **values):
    msg = DiagnosticArray()
    msg.header.stamp.sec = t
    fields = dict(fsm_code=0, error_code=0, error=0, error_axis_id=3)
    fields.update(values)
    items = [KeyValue(key=k, value=str(v)) for k, v in fields.items() if v is not None]
    msg.status = [DiagnosticStatus(name="arm/controller", values=items)]
    return msg


class ArmTests(unittest.TestCase):
    def setUp(self):
        self.domain, (self.rule,) = load(ARM)
        self.t = 0

    def observe(self, **values):
        self.t += 1
        return self.rule.observe(status(self.t, **values), self.t * 10**9)

    def test_last_match_is_a_transition(self):
        from .service import describe
        self.observe(fsm_code=21)
        self.assertIsNone(describe(self.rule,10**9)['hit_ms'])
        for _ in range(3):
            self.observe()
        self.assertIsNotNone(self.observe(fsm_code=21))
        self.observe(fsm_code=21)
        row = describe(self.rule,6*10**9)
        self.assertEqual(row['hit_ms'],5000)
        self.assertEqual(row['state'],'latched')
        self.assertIn('RobotCollisionStop',row['condition'])
        self.assertIn('error_code',row['clear'])
        self.assertNotIn('reason',row)

    def test_transition_and_clear(self):
        self.assertIsNone(self.observe(fsm_code=21))
        self.assertIsNone(self.observe(error_code=10017))
        self.observe()
        self.observe()
        self.assertIsNone(self.observe(fsm_name="RobotCollisionStop"))
        for invalid in [dict(feedback_valid="false"), dict(error=1), dict(error_code=3),
                        dict(error="bad"), dict(fsm_code=None)]:
            self.observe()
            self.observe()
            self.observe(**invalid)
            self.assertEqual(self.rule.clear_count, 0)
            self.assertTrue(self.rule.active)
        for _ in range(3):
            self.observe()
        self.assertFalse(self.rule.active)
        self.assertEqual(self.observe(fsm_name="RobotCollisionStop").reason, "collision_warning axis_id=3")
        self.assertIsNone(self.observe(error_code=10017))

    def test_axis(self):
        for axis in [1, 6, 0, 7, "3|other", None]:
            for _ in range(3):
                self.observe()
            reason = self.observe(error_code=10017, error_axis_id=axis).reason
            suffix = f" axis_id={axis}" if axis in (1, 6) else ""
            self.assertEqual(reason, "collision_warning" + suffix)

    def test_bad_and_replayed_samples(self):
        self.observe()
        rule = self.rule
        for t, now in [(1, 1), (0, 1), (2, 4), (4, 2)]:
            self.assertIsNone(rule.observe(status(t, fsm_code=21), now * 10**9))
        msg = status(3, fsm_code=21)
        msg.status.append(copy.deepcopy(msg.status[0]))
        self.assertIsNone(rule.observe(msg, 3 * 10**9))
        msg.status.pop()
        msg.status[0].values.append(msg.status[0].values[0])
        self.assertIsNone(rule.observe(msg, 3 * 10**9))
        msg.status[0].name = "other"
        self.assertIsNone(rule.observe(msg, 3 * 10**9))
        self.assertEqual((rule.skipped, rule.invalid, rule.samples), (4, 3, 1))
        self.assertIsNotNone(rule.observe(status(4, fsm_code=21), 4 * 10**9))

    def test_legacy_lock(self):
        with TemporaryDirectory() as folder, ExitStack() as stack:
            runtime = Path(folder)
            with (runtime / "snap-arm-collision.lock").open("a") as legacy:
                fcntl.flock(legacy, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    with ExitStack() as second:
                        acquire_locks(second, runtime, 7, resolve([self.rule]))
            acquire_locks(stack, runtime, 7, resolve([self.rule]))
            with self.assertRaises(BlockingIOError):
                with ExitStack() as second:
                    acquire_locks(second, runtime, 7, {})


class GenericTests(unittest.TestCase):
    def test_only_change_yaml(self):
        domain, rules = load(BASE)
        self.assertEqual(domain, 0)
        self.assertIs(resolve(rules)["/base/drive_fault"][0], Bool)
        events = [rules[0].observe(Bool(data=x), n) for n, x in
                  enumerate([False, True, True, False, False, True], 1)]
        self.assertEqual([e.stamp_ns for e in events if e], [2, 6])

    def test_numeric_fields(self):
        for kind, field, msg in [
            ("nav_msgs/msg/Odometry", "twist.twist.linear.x", Odometry()),
            ("sensor_msgs/msg/JointState", "velocity[0]", JointState())
        ]:
            cfg = yaml.safe_load(BASE.read_text())
            spec = cfg["rules"][0]
            spec["source"]["type"] = kind
            spec["conditions"] = {"field": field, "operator": ">", "value": 1.5}
            rule, = config(cfg)
            resolve([rule])
            for t in (1, 2):
                msg.header.stamp.sec = t
                if isinstance(msg, Odometry):
                    msg.twist.twist.linear.x = float(t)
                else:
                    msg.velocity = [float(t)]
                self.assertEqual(bool(rule.observe(msg, t * 10**9)), t == 2)
            spec["conditions"]["field"] = "no_such_field"
            with self.assertRaises(RuleError):
                resolve(config(cfg))

    def test_configuration(self):
        text = ARM.read_text()
        for bad in ["version: 2\n" + text, text.replace("version: 2", "version: 1"),
                    text.replace("21}", ".nan}"), text.replace("axis_id={error_axis_id}", "|x"),
                    text.replace("operator: \"==\"", 'operator: "eval"'), "ros_domain_id: 233\n" + text,
                    text.replace("arm/robot_status", "snap/event_recorder/trigger"),
                    text.replace("clear_samples: 3", "clear_samples: false"),
                    text.replace("field: fsm_code", "field: __class__"),
                    "x: &x [*x]", "!!python/object:builtins.list {}", text + (" " * 65536)]:
            with self.assertRaises(RuleError):
                parse_rules(bad)

    def test_shared_topic(self):
        data = yaml.safe_load(ARM.read_text())
        extra = copy.deepcopy(data["rules"][0])
        data["rules"].append(extra)
        with self.assertRaises(RuleError):
            config(data)
        extra["name"] = "other"
        self.assertEqual(len(resolve(config(data))["/arm/robot_status"][1]), 2)
        extra["source"]["reliability"] = "best_effort"
        with self.assertRaises(RuleError):
            config(data)
        extra["enabled"] = False
        self.assertEqual(len(config(data)), 1)


if __name__ == "__main__":
    unittest.main()
