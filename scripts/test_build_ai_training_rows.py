"""Regression tests for pre-race AI training features."""
import datetime as dt
import unittest
from build_ai_training_rows import build_rows


def race(date, race_no, winner=1, venue=1, ids=None):
    ids = ids or [str(1000 + i) for i in range(1, 7)]
    return {"date": date, "venue": venue, "race": race_no,
            "entries": [{"lane": i, "registration": ids[i-1],
                         "finish": (1 if i == winner else i + 1 if i < 6 else 6)}
                        for i in range(1, 7)]}


class TestTrainingRows(unittest.TestCase):
    def test_no_same_day_leakage(self):
        cards = [race("2026-01-02", 2, 2), race("2026-01-02", 1, 1)]
        rows = list(build_rows(cards))
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(x["prior_starts"] == 0 for x in rows))

    def test_prior_day_counts(self):
        cards = [race("2026-01-01", 1), race("2026-01-02", 1, 2)]
        rows = list(build_rows(cards))
        second = [r for r in rows if r["date"] == "2026-01-02"]
        self.assertEqual(len(second), 6)
        self.assertTrue(all(r["prior_starts"] == 1 for r in second))
        self.assertEqual(second[0]["prior_wins"], 1)
        self.assertEqual(second[1]["prior_wins"], 0)

    def test_expired_history(self):
        rows = list(build_rows([race("2024-01-01", 1),
                                race("2026-01-02", 1)]))
        self.assertTrue(all(r["prior_starts"] == 0 for r in rows[-6:]))

    def test_min_history(self):
        rows = list(build_rows([race("2026-01-01", 1),
                                race("2026-01-02", 1)], min_history=1))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["date"] == "2026-01-02" for r in rows))

    def test_invalid_card_excluded(self):
        card = race("2026-01-01", 1)
        card["entries"][1]["registration"] = card["entries"][0]["registration"]
        self.assertEqual(list(build_rows([card])), [])


if __name__ == "__main__":
    unittest.main()
