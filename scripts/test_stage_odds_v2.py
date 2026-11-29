import json
import tempfile
import unittest
from pathlib import Path
from stage_odds_v2 import publish

class StageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src=Path(self.tmp.name)/'source'
        self.dst=Path(self.tmp.name)/'public'
        self.day='2026-11-29'
        self.rel=Path('odds_v2/20261129/13-08.json')
        self.data=dict(schema_version=1,date=self.day,venue=13,race=8,
            checked_at='2026-11-29T12:00:00+09:00',is_fixed=False,
            odds={k:{'1':{'lower':2,'upper':3}} for k in
            ('trifecta','trio','exacta','quinella','quinella_place','win','place')},
            official_supplement={'win':{'2':{'status':'withdrawn'}}})
    def put(self,rel,data):
        p=self.src/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(data))
    def stage(self):
        self.put(self.rel,self.data)
        return publish(self.src,self.dst,self.day)
    def test_all_types_and_supplement(self):
        self.assertEqual(self.stage(),1)
        self.assertEqual(json.loads((self.dst/self.rel).read_text()),self.data)
    def test_older_snapshot(self):
        self.stage()
        self.data['checked_at']='2026-11-29T11:59:00+09:00'
        self.assertEqual(self.stage(),0)
        self.assertIn('12:00:00',(self.dst/self.rel).read_text())
    def test_newer_snapshot(self):
        self.stage()
        self.data['checked_at']='2026-11-29T12:00:30+09:00'
        self.assertEqual(self.stage(),1)
        self.assertIn('12:00:30',(self.dst/self.rel).read_text())
    def test_wrong_identity(self):
        self.data['race']=9
        with self.assertRaises(ValueError): self.stage()
        self.assertFalse((self.dst/self.rel).exists())
    def test_naive_time(self):
        self.data['checked_at']='2026-11-29T12:00:00'
        with self.assertRaises(ValueError): self.stage()
    def test_report_excluded(self):
        self.put(self.rel.parent/'collection-coverage.json',{})
        self.stage()
        self.assertFalse((self.dst/self.rel.parent/'collection-coverage.json').exists())
    def test_deadline(self):
        rel=Path('deadlines/20261129.json')
        d=dict(date=self.day,collected_at=self.data['checked_at'],venues={'13':{'races':{'8':'12:05'}}})
        self.put(rel,d)
        self.stage()
        self.assertEqual(json.loads((self.dst/rel).read_text()),d)
        self.assertEqual(list((self.dst/rel.parent).iterdir()),[self.dst/rel])
        d['collected_at']='2026-11-29T11:00:00+09:00'
        self.put(rel,d)
        self.stage()
        self.assertIn('12:00:00',(self.dst/rel).read_text())
    def test_same_directory(self):
        with self.assertRaises(ValueError): publish(self.src,self.src,self.day)

if __name__=='__main__':
    unittest.main()
