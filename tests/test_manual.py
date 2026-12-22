import hashlib, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'daily'))
import cloud

class Manual(unittest.TestCase):
    sha=hashlib.sha256(b'approved').hexdigest()
    url='https://www.tiktok.com/@retovisual70/video/1234567890123456789'
    def apply(self,text,duplicate=False,video=b'approved'):
        tag='rv70-review-2026-01-01-v1'
        event={'sender':{'login':cloud.OWNER},'comment':{'user':{'login':cloud.OWNER},'body':text,'html_url':'proof'},'issue':{'number':53,'body':'<!-- '+tag+' -->'}}
        row={'id':1,'tag_name':tag,'body':json.dumps(dict(status='APPROVED_PENDING_TIKTOK',approval_comment='ok',date='2026-01-01',sha256=self.sha,bytes=8))}
        rows=[row]
        if duplicate:rows.append({'tag_name':'old','body':json.dumps(dict(tiktok_url=self.url))})
        changes=[]
        def run(*args):
            if args[:2]==('release','download'):(Path(args[-1])/'video.mp4').write_bytes(video)
            if args[:2]==('release','edit'):changes.append(json.loads(args[-1]))
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,GITHUB_EVENT_PATH=d+'/event'),patch.object(cloud,'releases',return_value=rows),patch.object(cloud,'issues',return_value=[event['issue']]),patch.object(cloud,'api'),patch.object(cloud,'refresh_review_links'),patch.object(cloud,'gh',side_effect=run):
            Path(d+'/event').write_text(json.dumps(event))
            cloud.comment()
        return changes
    def test_verified_file_readonly(self):
        self.assertEqual(self.apply('VERIFICAR_ARCHIVO '+self.sha),[])
        with self.assertRaises(ValueError):self.apply('VERIFICAR_ARCHIVO '+self.sha,video=b'changed!')
    def test_registration(self):
        cmd=f'CONFIRMAR_PUBLICO {self.sha} {self.url} 2026-01-01T19:00:00-06:00'
        self.assertEqual(self.apply(cmd)[0]['status'],'PUBLISHED_OWNER_CONFIRMED')
        with self.assertRaises(ValueError):self.apply(cmd,True)
        for invalid in [cmd.replace(self.sha,'f'*64),cmd.replace('retovisual70','other'),f'REGISTRAR_PROGRAMADO {self.sha} {self.url}']:
            self.assertEqual(self.apply(invalid),[])

    def test_incomplete_prior_record_blocks_and_cannot_mask_missing_today(self):
        row={'tag_name':'rv70-review-2026-01-01-v1','body':json.dumps(dict(date='2026-01-01',status='APPROVED_PENDING_TIKTOK',approval_comment='approved'))}
        with patch.object(cloud,'releases',return_value=[row]),patch.object(cloud,'gh') as gh,patch.object(cloud,'api',return_value={'private':False}):
            with self.assertRaises(AssertionError):cloud.morning_check()
            cloud.prepare()
            gh.assert_not_called()
