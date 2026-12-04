"""Unit checks for the AI chronological backtest."""
import unittest
from backtest_ai_winner import evaluate, probability_scores


def race(date, winner):
    return [{"date": date, "venue": 1, "race": 1, "lane": lane,
             "registration": str(1000 + lane), "prior_starts": 0,
             "prior_wins": 0, "prior_same_lane_starts": 0,
             "prior_same_lane_wins": 0, "won": int(lane == winner)}
            for lane in range(1, 7)]


class TestBacktest(unittest.TestCase):
    def test_probabilities(self):
        scores = probability_scores(race("2026-01-01", 1), {}, {})
        self.assertEqual(len(scores), 6)
        self.assertAlmostEqual(sum(scores), 1.0)
        self.assertTrue(all(0 < p < 1 for p in scores))

    def test_chronological_split(self):
        rows = (race("2026-01-01", 1) + race("2026-01-02", 2)
                + race("2026-01-03", 1) + race("2026-01-04", 2)
                + race("2026-01-05", 1))
        result = evaluate(rows, 0.6)
        self.assertEqual(result["cutoff_test_date"], "2026-01-04")
        self.assertEqual(result["training_races"], 3)
        self.assertEqual(result["test_races"], 2)
        self.assertAlmostEqual(result["always_lane1_accuracy"], 0.5)

    def test_reject_one_day(self):
        with self.assertRaises(ValueError):
            evaluate(race("2026-01-01", 1))


if __name__ == "__main__":
    unittest.main()
