import unittest
from analysis_cache_parity import compare

class ParityTest(unittest.TestCase):
    def test_all_venues_and_order(self):
        rows=[dict(date="2026-12-15",venue=v,race=1,entries=[{"score":3}]) for v in range(1,25)]
        self.assertTrue(compare(rows,list(reversed(rows)))["passed"])
        changed=[dict(x) for x in rows]
        changed[23]["entries"]=[{"score":4}]
        result=compare(changed,rows)
        self.assertFalse(result["passed"])
        self.assertEqual(result["differences"],[{"race":["2026-12-15",24,1],"fields":["entries"]}])
        self.assertFalse(compare(rows[:-1],rows)["passed"])
        with self.assertRaises(ValueError):compare(rows+rows[:1],rows)

    def test_invariants_reject_invalid_rates_and_future_history(self):
        import datetime as dt
        from analysis_cache_parity import validate_analysis
        day=dt.date(2026,12,15)
        stats=dict(starts=2,classified=2,unclassified=0,wins=1,win_rate=50.0,top2=50.0,top3=100.0,st_samples=2,rank_samples=2,average_rank=2,recent_finishes=[{"date":"2026-12-14"}])
        record=dict(date=str(day),venue=1,race=1,history_end_exclusive=str(day),history_start="2025-12-15",entries=[dict(lane=1,motor_number=1,overall=stats,motor_history={"status":"exchange_date_unverified"})])
        self.assertTrue(validate_analysis([record],day)["passed"])
        stats["top2"]=20
        stats["recent_finishes"][0]["date"]=str(day)
        fields={x["field"] for x in validate_analysis([record],day)["errors"]}
        self.assertEqual(fields,{"lane1.overall.rates","lane1.overall.recent_date"})

if __name__=="__main__":unittest.main()
