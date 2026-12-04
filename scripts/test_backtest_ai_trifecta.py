"""Check 120-order generation and baseline scoring."""
import unittest
from backtest_ai_trifecta import select, evaluate


def fixture(date, winner=1, combo="1-2-3"):
    rows = [{"date": date, "venue": 1, "race": 1, "lane": lane,
             "prior_starts": 0, "prior_wins": 0,
             "prior_same_lane_starts": 0, "prior_same_lane_wins": 0,
             "won": int(lane == winner)} for lane in range(1, 7)]
    card = {"date": date, "venue": 1, "race": 1, "trifecta": {"combination": combo}}
    return rows, card


class TestTrifecta(unittest.TestCase):
    def test_ten_distinct_valid_orders(self):
        picks = select([.55, .2, .1, .07, .05, .03])
        all_picks = picks["main"] + picks["upset"]
        self.assertEqual((len(picks["main"]), len(picks["upset"])), (6, 4))
        self.assertEqual(len(set(all_picks)), 10)
        self.assertTrue(all(len(set(x.split("-"))) == 3 for x in all_picks))

    def test_baseline_comparison(self):
        a, ca = fixture("2026-01-01")
        b, cb = fixture("2026-01-02")
        report = evaluate(a+b, [ca, cb], fraction=.5)
        self.assertEqual(report["test_races"], 1)
        self.assertIn("lane_only_10_hit_rate", report)
        self.assertAlmostEqual(report["difference_vs_lane_only"],
                               report["total_hit_rate"]-report["lane_only_10_hit_rate"])


if __name__ == "__main__":
    unittest.main()
