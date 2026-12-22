from datetime import datetime
import json, sys, unittest, os, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'daily'))
import cloud

class DailyQueue(unittest.TestCase):
    def row(self,day='2026-12-22',status='APPROVED_PENDING_TIKTOK'):
        return dict(tag_name=cloud.PREFIX+day+'-v1',
                    assets=[{'name':name} for name in cloud.REVIEW_ASSETS],
                    body=json.dumps(dict(status=status,date=day,approval_comment='ok',sha256='a'*64)))

    def test_decoupled_gate_and_prepare(self):
        pending=[self.row(),self.row('2026-12-21','READY_FOR_REVIEW')]
        before=json.dumps(pending)
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,GITHUB_OUTPUT=tmp+'/out'),patch.object(cloud,'target_date',return_value='2026-12-23'),patch.object(cloud,'releases',return_value=pending),patch.object(cloud,'api',return_value={'private':False}),patch.object(cloud,'gh') as gh,patch.object(cloud,'content_history',return_value=['previous']),patch.object(cloud,'deliver') as deliver:
            cloud.gate()
            self.assertEqual(Path(tmp+'/out').read_text(),'allowed=true\n')
            cloud.prepare()
            gh.assert_called_once()
            self.assertEqual(gh.call_args.args[:3],('release','create','rv70-review-2026-12-23-v1'))
            self.assertIn('--draft',gh.call_args.args)
            self.assertEqual(deliver.call_args.args[2],['previous'])
            self.assertFalse(deliver.call_args.args[1]['published'])
            self.assertEqual(before,json.dumps(pending))
            pending.append(self.row('2026-12-23'))
            cloud.prepare()
            deliver.assert_called_once()

    def test_fail_closed(self):
        for status in ['FAILED_NEEDS_REVIEW','CORRECTION_REQUESTED','PREPARING','BUFFER_RESERVED','unknown']:
            self.assertFalse(cloud.can_prepare([self.row(status=status)],'2026-12-23'))
        self.assertFalse(cloud.can_prepare([self.row(),self.row()],'2026-12-23'))
        for status in cloud.TERMINAL|cloud.WAITING:
            self.assertFalse(cloud.can_prepare([self.row(status=status)],'2026-12-22'))
        for field,value in [('sha256','bad'),('approval_comment',None)]:
            r=self.row()
            r['body']=json.dumps({**cloud.state(r),field:value})
            self.assertFalse(cloud.can_prepare([r],'2026-12-23'))
        self.assertFalse(cloud.can_prepare([{**self.row(),'assets':[]}],'2026-12-23'))

    def test_no_stale_or_unnecessary_reminders(self):
        with patch.dict(os.environ,GENERATION_DATE='',CORRECTION_TAG=''),patch.object(cloud,'NOW',return_value=datetime(2026,12,23,8)),patch.object(cloud,'releases',return_value=[self.row(),self.row('2026-12-23')]),patch.object(cloud,'issue_for',return_value={'number':57}) as lookup,patch.object(cloud,'api') as api:
            cloud.notify()
            lookup.assert_called_once()
            api.assert_not_called()

    def test_one_mention_for_current_review(self):
        with patch.object(cloud,'NOW',return_value=datetime(2026,12,22,8)),patch.object(cloud,'releases',return_value=[self.row(status='READY_FOR_REVIEW')]),patch.object(cloud,'issue_for',return_value={'number':56,'body':'<!-- access-v2 -->'+'a'*64}),patch.object(cloud,'api',return_value=[]) as api:
            cloud.notify()
            body=api.call_args.args[1]['body']
            self.assertIn('@'+cloud.OWNER,body)
            self.assertIn('APROBAR '+'a'*64,body)
            api.reset_mock()
            api.return_value=[dict(body=body)]
            cloud.notify()
            api.assert_called_once()
