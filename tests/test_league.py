import copy,sys,unittest
from datetime import date,timedelta
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'daily'))
import league,catalog,generate,challenges,procedure,second_video as video

class LeagueTests(unittest.TestCase):
    def test_every_problem(self):
        questions=set()
        self.assertEqual(len(set(league.KINDS)),26)
        for *_,levels,slots in league.WEEK:
            for level,slot in zip(levels,slots):
                for k in slot.split():
                    for index in range(league.COUNT):
                        r=league.make(k,index,level)
                        catalog.validate_round(r)
                        self.assertEqual(len(procedure.worked(r)),3)
                        questions.add(tuple(r['question_lines']))
        self.assertEqual(len(questions),3744)

    def test_calendar(self):
        history=[];seen=set()
        for n in range(1008):
            day=date.fromisoformat(league.START)+timedelta(days=n)
            pack=league.select(history,None,day.isoformat())
            self.assertEqual(pack['topic'],'liga_'+str(day.weekday()))
            for r in pack['rounds']:
                key=catalog.exercise_key(r)
                self.assertNotIn(key,seen)
                seen.add(key)
            history.append(dict(episode=n,family='catalog_'+pack['topic'],rounds=pack['rounds']))
        self.assertEqual(len(seen),3024)
        with self.assertRaisesRegex(ValueError,'agotado'):
            league.select(history,None,'2030-01-01')

    def test_revision_and_corruption(self):
        day=league.START
        old=generate.plan('2026-12-22',history=[])
        self.assertEqual(old['duration_seconds'],106)
        data=generate.plan(day,history=[old])
        changed=generate.plan(day,2,[old,data],data['family'])
        self.assertNotEqual(data['family'],changed['family'])
        self.assertFalse(changed['published'] or changed['scheduled'])
        for key,bad in [('question_lines',['otro']),('next','?'),('procedure_steps',[])]:
            broken=copy.deepcopy(data)
            broken['rounds'][0][key]=bad
            with self.assertRaises(AssertionError):challenges.validate(broken)

    def test_render_each_mechanic(self):
        base=video.BASE;data=challenges.DATA
        try:
            video.BASE=Image.open(video.ROOT/'assets/presenter/base-aprobada.png').convert('RGBA')
            history=[];covered=set()
            for n in range(14):
                day=(date.fromisoformat(league.START)+timedelta(days=n)).isoformat()
                plan=generate.plan(day,history=history)
                history.append(plan)
                challenges.DATA=plan;challenges.board.cache_clear()
                self.assertEqual(challenges.state(plan['duration_seconds']-1)[1],'outro')
                for i,r in enumerate(plan['rounds']):
                    k=r['params']['topic']
                    if k in covered:continue
                    covered.add(k)
                    for phase in ('puzzle','answer','procedure1','procedure2','procedure3'):
                        self.assertEqual(challenges.board(i,phase,2).size,video.BASE.size)
            self.assertEqual(covered,set(league.KINDS))
        finally:
            video.BASE=base;challenges.DATA=data;challenges.board.cache_clear()
