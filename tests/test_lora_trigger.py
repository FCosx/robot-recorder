"""Exercise both ends of status telemetry without opening a radio."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from lora.agent import Agent, Journal
from lora.protocol import (EXTENDED_STATUS_REQUEST, EVENT_STATUS_REQUEST, MAX_FRAME, Op, Request, Response, Result, SOURCE_STATUS_REQUEST,
                           TRIGGER_STATUS_REQUEST, UPLINK_STATUS_REQUEST, read_trigger_status)
from lora.remote import Remote


class TriggerTelemetryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.robot = dict(domain=7, revision=54, connected=True, registered=True, bridge_running=True,
                          slot=1, sources=[dict(label='arm', slot=1, domain=7)])
        self.status = dict(state='idle', robot_domain=self.robot, robot_link='connected',
                           cloud=dict(configured=True, reachable='reachable', uplink='wifi'))
        api = Mock()
        api.status.return_value = self.status
        journal = Journal(Path(tmp.name)/'pi.db')
        self.addCleanup(journal.close)
        self.agent = Agent(api, journal)
        self.remote = Remote(bytes(32), Path(tmp.name)/'client.db', 'unused')
        self.remote.synchronized = True

    def poll(self, option=TRIGGER_STATUS_REQUEST):
        frame = self.agent.handle(Request(Op.STATUS, 1, data=option)).encode(bytes(32))
        self.assertLessEqual(len(frame), MAX_FRAME)
        self.remote.accept_snapshot(Response.decode(frame, bytes(32)))
        return self.remote.status()

    def test_counts_phases_and_air_budget(self):
        self.robot['sources'][0]['label'] = '机械臂控制器 1'
        self.robot['trigger'] = dict(state='waiting', total=32, ready=31)
        for name in (None, 'a'*48):
            self.status.update(name=name)
            d = self.poll()
            self.assertEqual(d['cloud']['uplink'], 'wifi')
            self.assertEqual(d['status']['robot_domain']['trigger'], self.robot['trigger'])
        self.status.update(name='event-monitor-'+'ff'*12, state='recording')
        for phase in ('WARMING','READY','CAPTURING','FINALIZING','COOLDOWN','DRAINING'):
            self.status.update(event=dict(state=phase,before=10,after=20),
                               bag_bytes=0 if phase in ('CAPTURING','FINALIZING') else None)
            d = self.poll()
            self.assertEqual(d['status']['event'], self.status['event'])
            self.assertFalse(d['can_start'] or d['can_stop'])
        self.status['event'].update(state='WARMING', waiting={'/image':'absent'})
        self.assertEqual(self.poll()['status']['event']['state'],'WAITING')

    def test_no_stale_or_cross_session_readiness(self):
        self.status.update(name='event-monitor-'+'aa'*12, state='recording',
                           event=dict(state='READY',before=5,after=10))
        for state in ('ready','invalid','conflict','offline','manual','latched'):
            self.robot['trigger'] = dict(state=state,total=1,ready=int(state=='ready'))
            self.assertEqual(self.poll()['status']['robot_domain']['trigger'],self.robot['trigger'])
        self.remote.telemetry_at -= 8
        self.assertIsNone(self.remote.status()['status']['robot_domain'].get('trigger'))
        self.assertNotIn('event', self.remote.status()['status'])
        self.poll()
        self.status['robot_link'] = 'lost'
        self.assertNotIn('event', self.poll()['status'])
        self.status.update(robot_link='connected',name='recording-test')
        self.assertNotIn('event', self.poll()['status'])

    def test_legacy_and_malformed(self):
        self.remote.accept_snapshot(self.agent.handle(Request(Op.SYNC, 1, data=bytes(16))))
        self.assertEqual(self.remote.status_request,EXTENDED_STATUS_REQUEST)
        self.poll(b"")
        self.assertEqual(self.remote.status_request,EVENT_STATUS_REQUEST)
        self.poll(b'')
        self.assertEqual(self.remote.status_request,TRIGGER_STATUS_REQUEST)
        self.poll(b'')
        self.assertEqual(self.remote.status_request,SOURCE_STATUS_REQUEST)
        self.robot['trigger'] = dict(state='ready', total=1, ready=1)
        legacy = self.poll(SOURCE_STATUS_REQUEST)['status']['robot_domain']
        self.assertNotIn('trigger', legacy)
        self.assertEqual(legacy['sources'][0]['label'],'arm')
        self.poll(b'')
        self.assertEqual(self.remote.status_request, UPLINK_STATUS_REQUEST)
        for raw in (bytes([162]),bytes([162,3,1,0,0,1,0]),bytes([162,255,1,1,0,1,0])):
            with self.assertRaises(ValueError):
                read_trigger_status(raw)

    def prepare_controls(self):
        self.status.update(event_available=True, can_start=True, robot_ready=True)
        self.poll(EVENT_STATUS_REQUEST)
        self.remote.catalog = ['/arm/robot_status', '/arm/joint_positions', '/snap/event_recorder/trigger']
        self.remote.catalog_revision = b'abcd1234'
        self.agent.catalog = dict(topics=self.remote.catalog, revision=self.remote.catalog_revision,
                                  created=self.agent.clock(), robot_revision=54)
        return dict(indices=[1], revision=self.remote.catalog_revision.hex(), before=5, after=10, merge=True)

    def queued(self, number):
        op, snapshot, data = self.remote.queue.get_nowait()
        self.remote.pending = None
        req = Request(op, number, snapshot.tick, snapshot.boot, snapshot.recording, data)
        return Request.decode(req.encode(bytes(32)), bytes(32))

    def test_event_windows_and_duplicate_delivery(self):
        body = self.prepare_controls()
        for before in (5, 10, 15, 20, 30, 40):
            for after in (5, 10, 15, 20, 30, 40):
                for merge in (False, True):
                    body.update(before=before, after=after, merge=merge)
                    self.remote.submit_event(Op.EVENT_START, body)
                    req = self.queued(100 * before + 2 * after + int(merge))
                    self.assertEqual(self.agent.handle(req).result, Result.ACCEPTED)
                    self.assertEqual(self.agent.handle(req).result, Result.ACCEPTED)
                    self.agent.api.event.assert_called_once_with('start', dict(
                        topics=['/arm/joint_positions'], robot_revision=54, before=before, after=after, merge=merge))
                    self.agent.api.event.reset_mock()

    def test_long_status(self):
        for before in (15,20,30,40):
            self.status.update(event=dict(state='READY',before=before,after=10,merge=True),
                               state='recording',name='event-monitor-'+'a'*24)
            self.assertEqual(self.poll(EXTENDED_STATUS_REQUEST)['status']['event']['before'],before)
            self.assertIsNone(self.poll(EVENT_STATUS_REQUEST)['status']['event']['before'])

    def test_event_rejections(self):
        body = self.prepare_controls()
        for change in (dict(indices=[2]), dict(before=2), dict(before=3), dict(before=8), dict(after=7), dict(merge=1), dict(indices=[])):
            with self.assertRaises(ValueError):
                self.remote.submit_event(Op.EVENT_START, {**body, **change})
        self.status.update(event_retry_blocked_10s=True)
        self.poll(EVENT_STATUS_REQUEST)
        with self.assertRaises(ValueError):
            self.remote.submit_event(Op.EVENT_START, {**body, 'before': 10})
        self.remote.submit_event(Op.EVENT_START, body)
        self.robot['revision'] += 1
        self.assertEqual(self.agent.handle(self.queued(2)).result, Result.CATALOG_CHANGED)
        self.poll(TRIGGER_STATUS_REQUEST)
        self.assertFalse(self.remote.status()['event_fresh'])
        self.agent.api.event.assert_not_called()

    def test_local_session_stop_and_trigger_guards(self):
        self.prepare_controls()
        token = 'a' * 24
        self.status.update(name='event-monitor-' + token, state='recording',
                           event=dict(session=token, state='READY', before=5, after=10, merge=True))
        d = self.poll(EVENT_STATUS_REQUEST)
        self.assertFalse(d['can_start'] or d['can_stop'])
        body = dict(session=d['event_session'], extend=False)
        self.remote.submit_event(Op.EVENT_TRIGGER, body)
        self.assertEqual(self.agent.handle(self.queued(2)).result, Result.ACCEPTED)
        self.agent.api.event.assert_called_once_with('trigger', {'session': token})
        self.status['event']['state'] = 'CAPTURING'
        self.status.update(bag_bytes=0)
        self.poll(EVENT_STATUS_REQUEST)
        with self.assertRaises(ValueError):
            self.remote.submit_event(Op.EVENT_TRIGGER, body)
        self.remote.submit_event(Op.EVENT_TRIGGER, {**body, 'extend': True})
        self.status['event']['state'] = 'READY'
        self.assertEqual(self.agent.handle(self.queued(3)).result, Result.EVENT_CHANGED)
        self.status.update(robot_link='lost', robot_ready=False)
        self.robot['connected'] = False
        d = self.poll(EVENT_STATUS_REQUEST)
        self.assertFalse(d['can_event_trigger'])
        self.assertTrue(d['can_event_stop'])
        self.remote.submit_event(Op.EVENT_STOP, body)
        delayed = self.queued(4)
        self.status.update(name='event-monitor-' + 'b'*24)
        self.status['event']['session'] = 'b'*24
        self.assertEqual(self.agent.handle(delayed).result, Result.EVENT_CHANGED)
        current = self.poll(EVENT_STATUS_REQUEST)
        with self.assertRaises(ValueError):
            self.remote.submit_event(Op.EVENT_STOP, body)
        self.remote.submit_event(Op.EVENT_STOP, dict(session=current['event_session']))
        self.assertEqual(self.agent.handle(self.queued(5)).result, Result.ACCEPTED)
        self.agent.api.event.assert_called_with('stop', {'session': 'b'*24})
        self.assertEqual(self.agent.api.event.call_count, 2)
