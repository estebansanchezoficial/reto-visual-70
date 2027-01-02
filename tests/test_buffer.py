import sys,unittest,json,os,tempfile,hashlib
from unittest.mock import patch
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'daily'))
import publish
import buffer_api

class BufferTests(unittest.TestCase):
    def record(self):
        return dict(status='APPROVED_PENDING_TIKTOK',date='2030-01-01',sha256='1'*64,music_embedded=True,approval_comment='https://github.com/example/comment-1',scheduled=False,published=False)

    def test_no_unapproved_or_already_attempted_version_can_be_sent(self):
        for state in ['READY_FOR_REVIEW','SUPERSEDED','BUFFER_RESERVED','SCHEDULED_VERIFIED_BUFFER','BUFFER_NEEDS_RECONCILIATION']:
            record=self.record();record['status']=state
            with self.assertRaises(ValueError):publish.validate(record)

    def test_only_final_music_mix_with_approval_is_eligible(self):
        for field,value in [('sha256','bad'),('approval_comment',None),('music_embedded',False),('scheduled',True),('published',True)]:
            record=self.record();record[field]=value
            with self.assertRaises(ValueError):publish.validate(record)

    def test_cdmx_19_is_next_day_01_utc_and_past_dates_stop(self):
        self.assertEqual(publish.validate(self.record(),datetime(2029,1,1,tzinfo=timezone.utc)),'2030-01-02T01:00:00Z')
        with self.assertRaises(ValueError):publish.validate(self.record(),datetime(2030,1,2,1,tzinfo=timezone.utc))

    def test_expired_approved_video_can_be_explicitly_rescheduled(self):
        record=self.record()
        record['date']='2026-12-16'
        now=datetime(2026,12,17,20,tzinfo=timezone.utc)
        with self.assertRaises(ValueError):
            publish.validate(record,now)
        with patch.dict(os.environ,{'BUFFER_PUBLICATION_DATE':'2026-12-18'}):
            self.assertEqual(publish.validate(record,now),'2026-12-19T01:00:00Z')
        with patch.dict(os.environ,{'BUFFER_PUBLICATION_DATE':'bad-date'}):
            with self.assertRaises(ValueError):publish.validate(record,now)
        with patch.dict(os.environ,{'BUFFER_PUBLICATION_DATE':'2026-12-16'}):
            with self.assertRaises(ValueError):publish.validate(record,now)

    def request(self,draft=False):
        return publish.payload('Cipher — Kevin MacLeod https://creativecommons.org/licenses/by/4.0/',f'https://github.com/{publish.cloud.REPO}/releases/download/rv70-publish-'+'1'*64+'/video.mp4','2030-01-02T01:00:00Z',draft)

    def test_ai_exact_channel_and_custom_time_are_mandatory(self):
        request=self.request()
        self.assertTrue(request['metadata']['tiktok']['isAiGenerated'])
        self.assertEqual(request['channelId'],buffer_api.CHANNEL_ID)
        self.assertEqual(request['mode'],'customScheduled')
        self.assertFalse(request['saveToDraft'])
        self.assertEqual(request['schedulingType'],'automatic')

    def test_transport_test_can_only_be_a_draft(self):
        request=self.request(True)
        self.assertTrue(request['saveToDraft']);self.assertNotIn('dueAt',request)
        post=dict(channelId=buffer_api.CHANNEL_ID,text=request['text'],metadata={'isAiGenerated':True},schedulingType='automatic',status='scheduled',assets=[{'source':request['assets'][0]['video']['url']}])
        with self.assertRaises(ValueError):publish.verify_post(post,request,draft=True)

    def test_lost_ai_or_different_time_fails_readback(self):
        request=self.request()
        good=dict(channelId=buffer_api.CHANNEL_ID,text=request['text'],metadata={'isAiGenerated':True},schedulingType='automatic',status='scheduled',dueAt=request['dueAt'],assets=[{'source':request['assets'][0]['video']['url']}])
        publish.verify_post(good,request)
        for changes in [{'metadata':{'isAiGenerated':False}},{'dueAt':'2030-01-02T02:00:00Z'},{'channelId':'other'},{'status':'draft'},{'assets':[{'source':'wrong.mp4'}]}]:
            with self.assertRaises(ValueError):publish.verify_post({**good,**changes},request)

    def test_private_or_unrelated_media_and_missing_credit_stop(self):
        for url in ['https://example.com/video.mp4','https://github.com/example/repo/releases/download/a/video.mp4']:
            with self.assertRaises(ValueError):publish.payload('Cipher Kevin MacLeod https://creativecommons.org/licenses/by/4.0/',url,None)
        with self.assertRaises(ValueError):publish.payload('missing credit',self.request()['assets'][0]['video']['url'],None)

    def test_dispatch_requires_both_flags_and_fresh_approval(self):
        cloud=publish.cloud
        video=b'approved-mp4';sha=hashlib.sha256(video).hexdigest()
        for enabled,recovered,status,count in [
            ('true','false','READY_FOR_REVIEW',0),
            ('false','true','READY_FOR_REVIEW',0),
            ('false','false','READY_FOR_REVIEW',0),
            ('true','true','READY_FOR_REVIEW',1),
            ('true','true','APPROVED_PENDING_TIKTOK',0),
        ]:
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);event_path=root/'event.json';tag='rv70-review-2030-01-01-v1'
                event={'sender':{'login':cloud.OWNER},'comment':{'user':{'login':cloud.OWNER},'body':'APROBAR '+sha,'html_url':'https://github.com/example/comment-1'},'issue':{'number':5,'body':'<!-- '+tag+' -->'}}
                event_path.write_text(json.dumps(event))
                release={'id':1,'tag_name':tag,'body':json.dumps({'status':status,'sha256':sha,'music_embedded':True})}
                def gh(*args,**kwargs):
                    if args[:2]==('release','download'):
                        folder=Path(args[args.index('--dir')+1]);(folder/'video.mp4').write_bytes(video)
                    return ''
                with patch.dict(os.environ,{'GITHUB_EVENT_PATH':str(event_path),'RV70_BUFFER_ENABLED':enabled,'RV70_BUFFER_RECOVERED':recovered}),patch.object(cloud,'NOW',return_value=datetime(2030,1,1,tzinfo=timezone.utc)),patch.object(cloud,'ROOT',root),patch.object(cloud,'releases',return_value=[release]),patch.object(cloud,'gh',side_effect=gh) as call,patch.object(cloud,'api'),patch.object(cloud,'refresh_review_links'):
                    cloud.comment()
                    dispatched=[c for c in call.call_args_list if c.args[:2]==('workflow','run')]
                    self.assertEqual(len(dispatched),count)


    @patch.object(buffer_api, "reserve_requests", return_value=None)
    def test_buffer_http_diagnostics_do_not_expose_key_or_response(self, reserve):
        import io
        from urllib.error import HTTPError
        for code, expected in [(401,'invalid or expired'),(403,'permissions'),(429,'rate limit'),(503,'server error')]:
            token='sensitive-test-key'
            error=HTTPError('https://api.buffer.com',code,'private details',{},io.BytesIO(b'sensitive-response'))
            with patch.dict(os.environ,{'BUFFER_API_KEY':token}),patch.object(buffer_api.urllib.request,'urlopen',side_effect=error):
                with self.assertRaises(RuntimeError) as caught:
                    buffer_api.query('query { account { id } }')
                message=str(caught.exception)
                self.assertIn(str(code),message)
                self.assertIn(expected,message)
                self.assertNotIn(token,message)
                self.assertNotIn('sensitive-response',message)


    def test_reconcile_does_not_repoll_already_sent_without_url(self):
        release={'tag_name':'rv70-review-2026-12-01-v1','created_at':'2026-12-01T00:00:00Z',
                 'body':json.dumps({'status':'BUFFER_SENT_PENDING_URL','buffer_status':'sent','buffer_post_id':'old-post'})}
        with patch.object(publish.cloud,'releases',return_value=[release]),patch.object(publish.buffer,'read_post') as read:
            publish.reconcile()
            read.assert_not_called()

    def test_reconcile_queries_only_one_newest_pending_post(self):
        releases=[]
        for day in ['01','02','03']:
            releases.append({'tag_name':f'rv70-review-2026-12-{day}-v1',
                             'created_at':f'2026-12-{day}T00:00:00Z',
                             'body':json.dumps({'status':'SCHEDULED_VERIFIED_BUFFER',
                                                'buffer_status':'scheduled','buffer_post_id':'post-'+day})})
        post={'channelId':buffer_api.CHANNEL_ID,'status':'scheduled','metadata':{'isAiGenerated':True}}
        with patch.object(publish.cloud,'releases',return_value=releases),patch.object(publish.buffer,'read_post',return_value=post) as read:
            publish.reconcile()
            self.assertEqual(read.call_count,1)
            self.assertEqual(read.call_args.args[0],'post-03')

    @patch.object(buffer_api, "reserve_requests", return_value=None)
    def test_network_failure_never_retries_a_creation(self, reserve):
        with patch.dict(os.environ,{'BUFFER_API_KEY':'test-only-token'}),patch.object(buffer_api.urllib.request,'urlopen',side_effect=TimeoutError) as request:
            with self.assertRaises(RuntimeError):buffer_api.create_post(self.request())
            self.assertEqual(request.call_count,1)

    def test_persistent_quota_and_midnight(self):
        import subprocess
        from contextlib import chdir
        from datetime import date
        with tempfile.TemporaryDirectory() as folder, chdir(folder):
            subprocess.run(['git','init','-q','--bare','remote.git'],check=True)
            for client in ['one','two']:
                subprocess.run(['git','init','-q',client],check=True)
                with chdir(client):
                    buffer_api._git('remote','add','origin',str(Path('../remote.git').resolve()))
            with patch.object(buffer_api,'_today',return_value=date(2030,1,1)) as day:
                with chdir('one'):
                    for _ in range(8):
                        buffer_api.take_slot()
                with chdir('two'), buffer_api.delivery_slots():
                    buffer_api.take_slot()
                    buffer_api.take_slot()
                    with self.assertRaises(RuntimeError):
                        buffer_api.take_slot()
                with chdir('one'), patch.dict(os.environ,BUFFER_API_KEY='fake'), patch.object(buffer_api.urllib.request,'urlopen') as send:
                    with self.assertRaisesRegex(RuntimeError,'daily limit'):
                        buffer_api.query('query { account { id } }')
                    send.assert_not_called()
                    day.return_value=date(2030,1,2)
                    buffer_api.take_slot()

    def test_unavailable_counter_blocks_send(self):
        with patch.object(buffer_api,'_git',side_effect=RuntimeError), patch.dict(os.environ,BUFFER_API_KEY='fake'), patch.object(buffer_api.urllib.request,'urlopen') as send:
            with self.assertRaises(RuntimeError):
                buffer_api.query('query { account { id } }')
            send.assert_not_called()
