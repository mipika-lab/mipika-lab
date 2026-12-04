import datetime as dt
import unittest
from create_ai_prediction import generate

class PredictionTests(unittest.TestCase):
    def setUp(self):
        self.deadline=dt.datetime.fromisoformat("2026-12-04T15:00:00+09:00")
        self.program=dict(date="2026-12-04",venue=1,race=1,entries=[dict(lane=i,registration=str(1000+i)) for i in range(1,7)])
        self.snapshot=dict(date="2026-12-04",venue=1,race=1,source="official_pre_race",observed_at="2026-12-04T14:40:00+09:00",
            entries=[dict(lane=i,registration=str(1000+i),exhibition_time=6.8+i/100) for i in range(1,7)],
            entry=dict(st_by_lane={str(i):".15" for i in range(1,7)}))
        self.rows=[dict(date="2026-12-04",venue=1,race=1,lane=i,registration=str(1000+i),
            prior_starts=0,prior_wins=0,prior_same_lane_starts=0,prior_same_lane_wins=0,
            prior_st_samples=0,prior_motor_starts=0) for i in range(1,7)]

    def test_six_plus_four_unique(self):
        result=generate(self.program,self.snapshot,self.rows,{}, {},self.deadline)
        self.assertEqual((len(result["main"]),len(result["upset"])),(6,4))
        self.assertEqual(len(set(result["main"]+result["upset"])),10)
        self.assertTrue(result["features"]["exhibition_st_used"])

    def test_reject_late_snapshot(self):
        self.snapshot["observed_at"]="2026-12-04T15:01:00+09:00"
        with self.assertRaises(ValueError):
            generate(self.program,self.snapshot,self.rows,{}, {},self.deadline)

    def test_reject_historical_recovery(self):
        self.snapshot["source"]="official_historical_exhibition"
        with self.assertRaises(ValueError):
            generate(self.program,self.snapshot,self.rows,{}, {},self.deadline)

    def test_reject_racer_mismatch(self):
        self.snapshot["entries"][0]["registration"]="9999"
        with self.assertRaises(ValueError):
            generate(self.program,self.snapshot,self.rows,{}, {},self.deadline)

if __name__=="__main__":
    unittest.main()
