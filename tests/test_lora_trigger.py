"""Exercise both ends of status telemetry without opening a radio."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from lora.agent import Agent, Journal
from lora.protocol import (MAX_FRAME, Op, Request, Response, SOURCE_STATUS_REQUEST,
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
