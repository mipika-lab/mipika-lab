import unittest
import datetime as dt
from copy import deepcopy
from plan_exhibition import plan,JST

class PlannerTest(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,1,10,25,tzinfo=JST)
        self.day="2026-12-01"
        self.d={"date":self.day,"collected_at":self.now.isoformat(),"venues":{"13":{"status":"parsed","cancelled_races":[],"races":{"1":"10:38"}}}}
        self.p={(13,1):{"schema_version":1,"date":self.day,"venue":13,"race":1,"entries":[{"lane":i,"registration":str(5000+i),"motor_number":i} for i in range(1,7)]}}
    def run_plan(self):
        return plan(self.d,self.p,self.now)
    def test_valid(self):
        self.assertEqual(self.run_plan(),[{"date":self.day,"venue":13,"race":1,"deadline":"10:38"}])
    def test_cancelled(self):
        self.d["venues"]["13"]["cancelled_races"]=[1]
        self.assertEqual(self.run_plan(),[])
    def test_past(self):
        self.d["venues"]["13"]["races"]["1"]="10:24"
        self.assertEqual(self.run_plan(),[])
    def test_too_early(self):
        self.d["venues"]["13"]["races"]["1"]="10:41"
        self.assertEqual(self.run_plan(),[])
    def test_stale(self):
        self.d["collected_at"]=(self.now-dt.timedelta(seconds=301)).isoformat()
        with self.assertRaises(ValueError): self.run_plan()
    def test_missing_program(self):
        self.p.clear()
        self.assertEqual(self.run_plan(),[])
    def test_wrong_program(self):
        self.p[(13,1)]["race"]=2
        self.assertEqual(self.run_plan(),[])
    def test_invalid_entries(self):
        self.p[(13,1)]["entries"][0]["motor_number"]=0
        self.assertEqual(self.run_plan(),[])
    def test_unknown_cancellation(self):
        self.d["venues"]["13"]["cancellation_check_error"]=True
        self.assertEqual(self.run_plan(),[])
    def test_all_venues(self):
        v=self.d["venues"]["13"]
        p=self.p[(13,1)]
        self.d["venues"]={str(i):deepcopy(v) for i in range(1,25)}
        self.p={(i,1):dict(p,venue=i) for i in range(1,25)}
        self.assertEqual([x["venue"] for x in self.run_plan()],list(range(1,25)))

if __name__=="__main__":
    unittest.main(verbosity=2)
