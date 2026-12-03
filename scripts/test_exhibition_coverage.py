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
    def test_fifteen_minute_window(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:25"),row(1,3,"12:31")]
        with patch.object(c,"exhibition_status",return_value="pending"):
            self.assertEqual(c.select_targets(rows,DAY,NOW),rows[:1])
    def test_retry_skips_complete_and_far_races(self):
        rows=[row(1,1,"12:05"),row(2,1,"12:10"),row(3,1,"12:20")]
        with patch.object(c,"exhibition_status",side_effect=["complete","pending"]):
            self.assertEqual(c.select_targets(rows,DAY,NOW,weather=False),rows[1:2])
    def test_completed_second_race_skipped(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:14"),row(1,3,"11:59")]
        with patch.object(c,"exhibition_status",return_value="complete"):
            self.assertEqual(c.select_targets(rows,DAY,NOW),rows[:1])
    def test_per_race_counts_agree(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:14"),row(1,3,None,"cancelled")]
        with patch.object(c,"exhibition_status",side_effect=["complete","times_only","cancelled"]):
            result=c.venue_coverage(rows,DAY,NOW,"parsed")
        self.assertEqual(result["races"],{"1":"complete","2":"times_only","3":"cancelled"})
        self.assertEqual((result["complete"],result["times_only"],result["cancelled"]),(1,1,1))
    def test_lap_only_does_not_require_turn(self):
        rows=[dict(boat=i,lap_time=36+i/10,turn_time=None) for i in range(1,7)]
        self.assertTrue(c.lap_complete(dict(rows=rows)))
        rows[0]["lap_time"]=None
        self.assertFalse(c.lap_complete(dict(rows=rows)))
        rows[0]["lap_time"]=float("inf")
        self.assertFalse(c.lap_complete(dict(rows=rows)))
    def test_lap_duplicate_boat_rejected(self):
        rows=[dict(boat=1,lap_time=36) for _ in range(6)]
        self.assertFalse(c.lap_complete(dict(rows=rows)))
    def test_missing_past_race_not_backdated(self):
        self.assertEqual(c.exhibition_status(row(1,1,"11:59"),DAY,NOW),"missed")
if __name__=="__main__":unittest.main()
