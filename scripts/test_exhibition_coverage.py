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
            self.assertEqual(c.select_targets(rows,DAY,NOW,weather=False),rows[:2])
    def test_late_order_recheck(self):
        rows=[row(1,1,"12:04"),row(2,1,"12:06"),row(3,1,"11:59")]
        with patch.object(c,"exhibition_status",return_value="complete"):
            self.assertEqual(c.select_targets(rows,DAY,NOW,weather=False),rows[:1])
    def test_order_change_does_not_reuse_old_st(self):
        previous=dict(status="order_only",order=[1,2,3,4,5,6],st_by_lane={"1":".12"})
        current=dict(status="order_only",order=[1,2,6,3,4,5],st_by_lane={"6":".05"})
        self.assertEqual(c.merge_entry(previous,current),current)
        self.assertEqual(c.merge_entry(previous,dict(status="unverified",order=None)),previous)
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
    def test_missing_past_race_not_backdated(self):
        self.assertEqual(c.exhibition_status(row(1,1,"11:59"),DAY,NOW),"missed")
if __name__=="__main__":unittest.main()
