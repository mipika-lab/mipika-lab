import datetime as dt
import unittest
from build_analysis import motor_summary

class MotorCycleTests(unittest.TestCase):
    def test_boundaries(self):
        rows=[dict(_date=d,_race=1,_venue=3,registration="5264",course=1,finish=1,_exhibition_rank=1) for d in ("2026-05-10","2026-05-11","2026-12-01","2026-12-02")]
        result=motor_summary(rows,dt.date(2026,5,11),dt.date(2026,12,2))
        self.assertEqual([r["date"] for r in result["usage_history"]],["2026-12-01","2026-05-11"])
        self.assertEqual(result["history_count"],2)
    def test_unknown(self):
        result=motor_summary([],None,dt.date(2026,12,2))
        self.assertEqual(result["status"],"exchange_date_unverified")
        self.assertNotIn("ai_rating",result)
    def test_empty(self):
        result=motor_summary([],dt.date(2026,5,11),dt.date(2026,12,2))
        self.assertEqual(result["history_count"],0)
        self.assertEqual(result["ai_rating"]["status"],"insufficient_samples")

if __name__=="__main__":
    unittest.main()
