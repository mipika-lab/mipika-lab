import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_analysis import motor_summary

class MotorCycleTests(unittest.TestCase):
    def test_boundary_and_unknown(self):
        rows=[dict(_date=d,_race=1,_venue=3,registration="5264",finish=1,course=1,start_status="normal",st=.15,_exhibition_rank=1) for d in ("2026-05-10","2026-05-11","2026-12-01","2026-12-02")]
        day=dt.date(2026,12,2)
        verified=motor_summary(rows,dt.date(2026,5,11),day)
        self.assertEqual([r["date"] for r in verified["usage_history"]],["2026-12-01","2026-05-11"])
        self.assertEqual(verified["history_count"],2)
        unknown=motor_summary(rows,None,day)
        self.assertEqual(unknown["status"],"exchange_date_unverified")
        self.assertNotIn("ai_rating",unknown)
        self.assertNotIn("usage_history",unknown)
        self.assertEqual(len(unknown["unverified_usage_history"]),3)

if __name__=="__main__":
    unittest.main()
