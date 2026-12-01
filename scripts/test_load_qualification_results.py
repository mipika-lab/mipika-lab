import unittest
import tempfile
import json
from pathlib import Path
from load_qualification_results import load_totals

class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.manifest=dict(venue=13,meeting_id="13:2026-12-01",day="2026-12-01",start="2026-12-01",roster=list(range(5001,5007)),reviewed_schedule={"2026-12-01:01":[10,8,6,4,2,1]})
        self.race=dict(schema_version=1,date="2026-12-01",venue=13,race=1,entries=[dict(lane=i,registration=str(5000+i),finish=i,finish_status=f"{i:02d}",start_status="normal") for i in range(1,7)])
        self.path=self.root/"20261201"/"13-01.json"
        self.path.parent.mkdir()
        self.write()
    def write(self):
        self.path.write_text(json.dumps(self.race),encoding="utf-8")
    def test_valid(self):
        out=load_totals(self.root,self.manifest)
        self.assertEqual(out["cumulative_points"]["5001"],10)
        self.assertEqual(out["cumulative_starts"]["5006"],1)
        self.assertFalse(out["verified"])
    def test_missing(self):
        self.path.unlink()
        with self.assertRaises(FileNotFoundError): load_totals(self.root,self.manifest)
    def test_identity(self):
        for field,value in [("venue",14),("race",2),("date","2026-11-30"),("schema_version",2)]:
            with self.subTest(field=field):
                old=self.race[field]
                self.race[field]=value
                self.write()
                with self.assertRaises(ValueError): load_totals(self.root,self.manifest)
                self.race[field]=old
    def test_bad_key(self):
        self.manifest["reviewed_schedule"]={"../bad":[10,8,6,4,2,1]}
        with self.assertRaises(ValueError): load_totals(self.root,self.manifest)
    def test_two_races(self):
        self.manifest["reviewed_schedule"]["2026-12-01:02"]=[12,10,8,6,4,2]
        self.race["race"]=2
        self.path.with_name("13-02.json").write_text(json.dumps(self.race),encoding="utf-8")
        out=load_totals(self.root,self.manifest)
        self.assertEqual(out["cumulative_points"]["5001"],22)
        self.assertEqual(out["cumulative_starts"]["5001"],2)
        self.assertEqual(out["result_key"],"2026-12-01:02")
if __name__=="__main__": unittest.main(verbosity=2)
