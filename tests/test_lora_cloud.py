"""Cloud actions are tiny authenticated commands, not bag data over LoRa."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from lora.agent import Agent, Journal
from lora.protocol import (CLOUD_PHASES, CLOUD_REACH, CLOUD_TELEMETRY, DOMAIN_STATUS_REQUEST,
                           UPLINK_STATUS_REQUEST, MAX_FRAME, Op, Request,
                           Response, Result, ZERO, recording_token)
from lora.remote import Remote

KEY=bytes(range(32))

class API:
    def __init__(self):
        self.value={'state':'idle','can_start':True,'name':None,'topics':[],
                    'cloud':{'configured':True,'mode':'manual','reachable':'reachable','state':'idle','progress':0,'name':None}}
        self.calls=[]
        self.rows=[{'name':'recording-test','bytes':42,'started_at':None,'duration_seconds':2,'total_messages':20,
                    'upload':{'state':'uploaded','progress':100}}]
    def status(self):return self.value.copy()
    def recordings(self,offset):return {'recordings':self.rows,'total':1,'next_offset':None}
    def cloud(self):return self.value['cloud']
    def upload(self,name):self.calls.append(('upload',name))
    def upload_mode(self,mode):self.calls.append(('mode',mode))
    def stop_uploads(self):self.calls.append(('stop_uploads',))

class RadioCloudTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.api=API();self.journal=Journal(Path(self.temp.name)/'commands.sqlite');self.addCleanup(self.journal.close)
        self.agent=Agent(self.api,self.journal,lambda:1000)
        self.remote=Remote(KEY,Path(self.temp.name)/'remote.sqlite','unused')
        self.remote.accept_snapshot(self.agent.handle(Request(Op.STATUS,1)))
        self.remote.synchronized=True;self.remote.needs_refresh=False
    def test_status_maximum_name_and_cloud_fields_fit_packet(self):
        self.api.value.update(name='recording-'+'1'*38,state='recording',elapsed_seconds=5)
        self.api.value['cloud'].update(name='recording-test',state='paused',progress=75)
        response=self.agent.handle(Request(Op.STATUS,2));frame=response.encode(KEY)
        self.assertLessEqual(len(frame),MAX_FRAME)
        decoded=Response.decode(frame,KEY).as_dict()
        self.assertEqual(decoded['cloud']['mode'],'manual');self.assertEqual(decoded['cloud']['state'],'paused')
        self.assertEqual(decoded['cloud']['progress'],75)
    def test_uplink_bits_are_opt_in_and_preserve_domain_and_frame_length(self):
        self.api.value.update(name='r'*48, robot_domain={'domain':7,'revision':2,'connected':True})
        for path in ('wifi','router',None):
            self.api.value['cloud'].update(uplink=path,mode='automatic',queued=1,state='uploading',progress=44)
            old=self.agent.handle(Request(Op.STATUS,5,data=DOMAIN_STATUS_REQUEST))
            self.assertIsNone(old.as_dict()['cloud']['uplink'])
            frame=self.agent.handle(Request(Op.STATUS,6,data=UPLINK_STATUS_REQUEST)).encode(KEY)
            self.assertEqual(len(frame),len(old.encode(KEY)))
            self.assertLessEqual(len(frame),MAX_FRAME)
            self.remote.accept_snapshot(Response.decode(frame,KEY))
            cloud=self.remote.status()['cloud']
            self.assertEqual(cloud['uplink'],path)
            self.assertEqual((cloud['mode'],cloud['queued'],cloud['progress']),('automatic',1,44))
            self.assertEqual(self.remote.robot_domain['domain'],7)
        self.api.value['cloud'].update(reachable='unreachable',uplink='wifi')
        self.assertIsNone(self.agent.handle(Request(Op.STATUS,7,data=UPLINK_STATUS_REQUEST)).as_dict()['cloud']['uplink'])

    def test_old_agent_no_domain_reply_falls_back_to_domain_request(self):
        remote=Remote(KEY,Path(self.temp.name)/'old.sqlite','unused')
        self.assertEqual(remote.status_request,UPLINK_STATUS_REQUEST)
        remote.accept_snapshot(self.agent.handle(Request(Op.STATUS,1)))
        self.assertEqual(remote.status_request,DOMAIN_STATUS_REQUEST)
        self.assertIsNone(remote.cloud['uplink'])
    def test_upload_and_mode_are_fresh_idempotent_actions(self):
        self.agent.recording_transfers[Op.RECORDINGS]={'revision':b'list-rev','created':1000,
                                                     'value':{'r':[['recording-test',42,None,2,20]]}}
        upload=Request(Op.UPLOAD,10,tick=1000,boot=self.agent.boot,data=b'list-rev'+recording_token('recording-test'))
        self.assertEqual(self.agent.handle(upload).result,Result.ACCEPTED)
        self.assertEqual(self.agent.handle(upload).result,Result.ACCEPTED)
        self.assertEqual(self.api.calls,[('upload','recording-test')])
        mode=Request(Op.UPLOAD_MODE,11,tick=1000,boot=self.agent.boot,data=b'\x01')
        self.assertEqual(self.agent.handle(mode).result,Result.ACCEPTED)
        self.assertEqual(self.agent.handle(mode).result,Result.ACCEPTED)
        self.assertEqual(self.api.calls[-1],('mode','automatic'))
        expired=Request(Op.UPLOAD_MODE,12,tick=900,boot=self.agent.boot,data=b'\x00')
        self.assertEqual(self.agent.handle(expired).result,Result.EXPIRED)
    def test_radio_updates_uploaded_badge_without_catalog_reload(self):
        self.remote.recordings=[['recording-test',42,None,2,20]]
        self.api.value['cloud'].update(state='uploaded',name='recording-test',progress=100)
        self.remote.accept_snapshot(self.agent.handle(Request(Op.STATUS,2)))
        self.assertEqual(self.remote.status()['recordings_upload']['recording-test']['state'],'uploaded')
        self.remote.received_at-=100
        self.assertIsNone(self.remote.status()['cloud'])
    def test_completed_jobs_sync_even_if_terminal_status_poll_was_missed(self):
        from lora.protocol import JSONTransfer
        revision=b'list-rev'
        rows=[['recording-test',42,None,2,20],['recording-second',42,None,2,20]]
        self.agent.recording_transfers[Op.RECORDINGS]={'revision':revision,'created':1000,'value':{'r':rows}}
        self.remote.recordings=rows;self.remote.recordings_revision=revision;self.remote.recordings_loaded=True
        self.api.value['cloud'].update(revision=7,state='uploading',name='recording-second',
                                      uploads={'recording-test':{'state':'uploaded'},'recording-second':{'state':'uploading'}})
        self.remote.accept_snapshot(self.agent.handle(Request(Op.STATUS,5)))
        for number in range(20,30):
            op,_,data=self.remote.next_cloud_request()
            response=self.agent.handle(Request(op,number,data=data))
            self.assertLessEqual(len(response.encode(KEY)),MAX_FRAME)
            self.remote.accept_cloud(response)
            if self.remote.cloud_transfer is None:break
        self.assertEqual(self.remote.recordings_upload['recording-test']['state'],'uploaded')
        self.assertEqual(self.remote.upload_revision,7)
        self.assertIsNone(self.remote.next_cloud_request())

    def test_mutation_rejected_without_fresh_loaded_selection(self):
        self.remote.recordings=[['recording-test',42,None,2,20]]
        self.remote.recordings_revision=b'list-rev'
        with self.assertRaises(ValueError):self.remote.upload_recording('wrong','bad')
        self.remote.upload_recording('recording-test',b'list-rev'.hex())
        op,_,data=self.remote.queue.get_nowait();self.assertEqual(op,Op.UPLOAD)
        self.assertEqual(len(data),16)

    def test_stop_upload_is_fresh_idempotent_and_available_while_cloud_is_offline(self):
        self.api.value['cloud'].update(reachable='unreachable', state='compressing', queued=1)
        request = Request(Op.UPLOAD_STOP, 20, tick=1000, boot=self.agent.boot)
        self.assertEqual(self.agent.handle(request).result, Result.ACCEPTED)
        self.assertEqual(self.agent.handle(request).result, Result.ACCEPTED)
        self.assertEqual(self.api.calls, [('stop_uploads',)])
        expired = Request(Op.UPLOAD_STOP, 21, tick=900, boot=self.agent.boot)
        self.assertEqual(self.agent.handle(expired).result, Result.EXPIRED)
        self.remote.accept_snapshot(self.agent.handle(Request(Op.STATUS, 22)))
        self.remote.stop_uploads()
        self.assertEqual(self.remote.queue.get_nowait()[0], Op.UPLOAD_STOP)
        self.assertEqual(self.remote.pending, 'cloud-stop')

    def test_offline_cloud_disables_upload_and_mode_but_telemetry_retains_stop_state(self):
        self.api.value['cloud'].update(reachable='unreachable', state='stopped', queued=0)
        response = self.agent.handle(Request(Op.STATUS, 20))
        self.assertLessEqual(len(response.encode(KEY)), MAX_FRAME)
        self.remote.accept_snapshot(response)
        self.assertEqual(self.remote.status()['cloud']['state'], 'stopped')
        self.assertEqual(self.remote.status()['cloud']['queued'], 0)
        with self.assertRaises(ValueError):
            self.remote.set_upload_mode('automatic')
        with self.assertRaises(ValueError):
            self.remote.upload_recording('recording-test', '0000000000000000')
        self.api.value['cloud'].update(state='queued', queued=3)
        self.assertEqual(self.agent.handle(Request(Op.STATUS, 21)).as_dict()['cloud']['queued'], 1)

    def test_radio_checks_exact_copy_and_carries_delete_or_reupload_intent(self):
        import threading
        name = 'recording-test'
        self.api.copies = lambda names: {name:'trash'}
        def transfer(number):
            active = self.remote.data_transfer
            request = Request(active['op'], number, data=active['transfer'].request()+active['selector'])
            self.assertLessEqual(len(request.encode(KEY)), MAX_FRAME)
            reply = self.agent.handle(request)
            self.remote.accept_metadata(reply)
        self.remote.refresh_recordings(0)
        for i in range(10,60):
            transfer(i)
            if self.remote.data_transfer is None:break
        self.assertEqual(self.remote.status()['recordings_upload'][name]['copy'],'trash')
        self.api.copies = lambda names: {name:'removed'}
        answers = []
        thread = threading.Thread(target=lambda:answers.append(self.remote.check_copy(name)))
        thread.start()
        for _ in range(100):
            if self.remote.data_transfer:break
            time.sleep(.005)
        for i in range(60,100):
            transfer(i)
            if self.remote.data_transfer is None:break
        thread.join(1)
        self.assertEqual(answers,['removed'])
        self.assertEqual(self.remote.status()['recordings_upload'][name]['copy'],'removed')
        rev = self.remote.recordings_revision
        self.api.upload = lambda name, reupload: self.api.calls.append((name,reupload))
        self.api.delete = lambda name, confirmed: self.api.calls.append((name,confirmed))
        for i, (op, flag, expected) in enumerate(((Op.UPLOAD,b'R',True),(Op.DELETE,b'!','risk'),(Op.DELETE,b'A','available')),100):
            request = Request(op,i,tick=1000,boot=self.agent.boot,data=rev+recording_token(name)+flag)
            self.assertLessEqual(len(request.encode(KEY)),MAX_FRAME)
            self.assertEqual(self.agent.handle(request).result, Result.ACCEPTED)
            self.assertEqual(self.api.calls[-1],(name,expected))
        invalid = Request(Op.DELETE,105,tick=1000,boot=self.agent.boot,data=rev+recording_token(name)+b'R')
        self.assertEqual(self.agent.handle(invalid).result,Result.INVALID_RECORDING)

    def test_stopped_upload_recordings_list_can_still_be_opened(self):
        self.api.rows[0]['upload'] = {'state':'stopped', 'progress':0}
        self.remote.refresh_recordings(0)
        for number in range(20, 100):
            transfer = self.remote.data_transfer
            response = self.agent.handle(Request(Op.RECORDINGS, number,
                data=transfer['transfer'].request()+transfer['selector']))
            self.remote.accept_metadata(response)
            if self.remote.data_transfer is None:
                break
        self.assertIsNone(self.remote.recordings_error)
        self.assertTrue(self.remote.recordings_loaded)
        self.assertEqual(self.remote.recordings_upload['recording-test']['state'], 'stopped')

    def test_return_to_manual_uses_fresh_radio_even_when_cloud_is_offline(self):
        for reachable in ('unreachable', 'unknown'):
            with self.subTest(reachable=reachable):
                self.api.value['cloud'].update(mode='automatic', reachable=reachable)
                self.remote.accept_snapshot(self.agent.handle(Request(Op.STATUS, 50)))
                self.remote.set_upload_mode('manual')
                op, _, data = self.remote.queue.get_nowait()
                self.assertEqual(op, Op.UPLOAD_MODE)
                self.assertEqual(data, b'\x00')
                self.assertEqual(self.remote.pending, 'cloud')
                self.remote.pending = None
                with self.assertRaises(ValueError):
                    self.remote.set_upload_mode('automatic')
        self.remote.received_at -= 100
        with self.assertRaises(ValueError):
            self.remote.set_upload_mode('manual')
