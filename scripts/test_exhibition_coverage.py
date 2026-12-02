import unittest
import datetime as dt
from unittest.mock import patch
import collect_race_conditions as c
DAY="2026-12-02"
NOW=dt.datetime.fromisoformat(DAY+"T12:00:00+09:00")
def row(v,n,t,status="scheduled"):
    return dict(venue=v,race=n,deadline=t,status=status)
class CoverageTest(unittest.TestCase):
    def test_all_venues_and_overlapping_windows(self):
        rows=[row(v,n,t) for v in range(1,25) for n,t in [(1,"12:05"),(2,"12:14"),(3,"12:40")]]
        rows.append(row(1,4,None,"cancelled"))
        with patch.object(c,"exhibition_status",return_value="pending"):
            targets=c.select_targets(rows,DAY,NOW)
        self.assertEqual(len(targets),48)
        self.assertEqual({r["venue"] for r in targets},set(range(1,25)))
    def test_completed_second_race_skipped(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:14"),row(1,3,"11:59")]
        with patch.object(c,"exhibition_status",return_value="complete"):
            self.assertEqual(c.select_targets(rows,DAY,NOW),rows[:1])
    def test_missing_past_race_not_backdated(self):
        self.assertEqual(c.exhibition_status(row(1,1,"11:59"),DAY,NOW),"missed")
if __name__=="__main__":unittest.main()
