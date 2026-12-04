import datetime as dt
import unittest
from build_analysis import motor_summary, data_rating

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

    def test_new_cycle_cannot_inherit_old_rating(self):
        exchange=dt.date(2026,11,25)
        as_of=dt.date(2026,12,4)
        old=[dict(_date=(exchange-dt.timedelta(days=i+1)).isoformat(),_race=1,_venue=20,registration="5264",course=1,finish=1,_exhibition_rank=1,_lap_time_rank=1,_straight_time_rank=1) for i in range(30)]
        new=[dict(_date="2026-11-25",_race=1,_venue=20,registration="5001",course=6,finish=6,_exhibition_rank=6)]
        same_day=[dict(new[0],_date=as_of.isoformat(),_race=2,finish=1,_exhibition_rank=1)]
        r=motor_summary(old+new+same_day,exchange,as_of)
        self.assertEqual(r["cycle_start"],exchange.isoformat())
        self.assertEqual(r["history_count"],1)
        self.assertEqual(r["previous_record"]["registration"],"5001")
        self.assertEqual(r["covered"]["average_exhibition_rank"],6)
        self.assertEqual(r["ai_rating"]["classified_samples"],1)
        self.assertEqual(r["ai_rating"]["lap_time_samples"],0)
        self.assertEqual(r["ai_rating"]["straight_time_samples"],0)
        self.assertEqual(r["ai_rating"]["status"],"insufficient_samples")
        self.assertIsNone(r["ai_rating"]["overall"])
        empty=motor_summary(old,exchange,as_of)
        self.assertEqual(empty["history_count"],0)
        self.assertIsNone(empty["ai_rating"]["overall"])

    def test_rating_evidence(self):
        stats=dict(classified=20,exhibition_samples=20,top2=50,average_exhibition_rank=3)
        adjusted=dict(samples=20,mean_top2_residual=.1)
        r=data_rating(stats,stats,adjusted,[{"_exhibition_rank":3}]*20)
        self.assertEqual(r["status"],"provisional")
        self.assertEqual(r["adjusted_top2_delta"],10)
        self.assertEqual(r["individual_foot_status"],"not_measured")
        self.assertIsNone(r["stretch"])
        self.assertEqual(r["exhibition_rank_sd"],0)

if __name__=="__main__":
    unittest.main()
