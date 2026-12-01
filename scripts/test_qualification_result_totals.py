import unittest
from qualification_result_totals import expected_totals

class TotalsTest(unittest.TestCase):
    def setUp(self):
        self.roster=list(range(5001,5007))
        self.key="2026-12-01:01"
        self.race=dict(date="2026-12-01",venue=13,race=1,entries=[dict(lane=i,registration=str(r),finish=i,finish_status=f"{i:02d}",start_status="normal") for i,r in enumerate(self.roster,1)])
        self.args=dict(meeting_id="13:2026-12-01",venue=13,day="2026-12-01",start="2026-12-01",roster=self.roster,races=[self.race],reviewed_schedule={self.key:[10,8,6,4,2,1]})
    def run_totals(self,**kw): return expected_totals(**(self.args|kw))
    def adjustment(self,e,net,starts=1):
        return dict(reviewed=True,source="synthetic test record",finish_status=e["finish_status"],start_status=e["start_status"],net_points=net,starts=starts)
    def test_normal(self):
        out=self.run_totals()
        self.assertEqual(list(out["cumulative_points"].values()),[10,8,6,4,2,1])
        self.assertFalse(out["verified"])
    def test_penalty(self):
        a=self.adjustment(self.race["entries"][0],5)
        self.assertEqual(self.run_totals(reviewed_adjustments={self.key+":5001":a})["cumulative_points"]["5001"],5)
    def test_incident(self):
        e=self.race["entries"][-1]
        e.update(finish=None,finish_status="F",start_status="F")
        adjustments={self.key+":"+x["registration"]:self.adjustment(x,10-i if i<5 else 0,1 if i<5 else 0) for i,x in enumerate(self.race["entries"])}
        out=self.run_totals(reviewed_adjustments=adjustments)
        self.assertEqual(out["cumulative_starts"]["5006"],0)
        self.assertEqual(out["cumulative_points"]["5006"],0)
    def test_unreviewed_incident(self):
        self.race["entries"][-1].update(finish=None,finish_status="F",start_status="F")
        with self.assertRaises(ValueError): self.run_totals()
    def test_mismatch(self):
        a=self.adjustment(self.race["entries"][0],5)
        a["finish_status"]="F"
        with self.assertRaises(ValueError): self.run_totals(reviewed_adjustments={self.key+":5001":a})
    def test_missing_race(self):
        with self.assertRaises(ValueError): self.run_totals(races=[])
    def test_duplicate_race(self):
        with self.assertRaises(ValueError): self.run_totals(races=[self.race,self.race])
    def test_unused_adjustment(self):
        with self.assertRaises(ValueError): self.run_totals(reviewed_adjustments={self.key+":9999":self.adjustment(self.race["entries"][0],5)})
if __name__=="__main__": unittest.main(verbosity=2)
