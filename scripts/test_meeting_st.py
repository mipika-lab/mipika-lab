import datetime as dt
import unittest
from meeting_st import meeting_st, verified_meeting_start, reviewed_meeting_days
from build_analysis import build

DAY = dt.date(2026, 12, 1)
def race(number, meeting_day=1, venue=13):
    return dict(venue=venue, race=number, meeting_day=meeting_day,
                entries=[dict(lane=i+1, registration=str(4000+i),
                              st=st, start_status=status)
                         for i,(st,status) in enumerate([
                             (.10,"normal"),(.10,"normal"),(.20,"normal"),
                             (None,"F"),(None,"L"),(None,"absent")])])

class MeetingSTTest(unittest.TestCase):
    def test_rank_ties_and_exclusions(self):
        result=meeting_st([(DAY,race(1)),(DAY,race(2))],13,DAY,DAY,2)
        self.assertEqual(result["4000"],dict(average_st=.1,average_rank=1,samples=1))
        self.assertEqual(result["4001"]["average_rank"],1)
        self.assertEqual(result["4002"]["average_rank"],3)
        self.assertEqual(len(result),3)
    def test_coverage(self):
        prev=DAY-dt.timedelta(days=1)
        records=[(prev,race(i)) for i in range(1,13)]+[(DAY,race(1,2))]
        self.assertEqual(verified_meeting_start(records,13,DAY,2,2),prev)
        self.assertIsNone(verified_meeting_start(records[:-1],13,DAY,2,2))
        self.assertIsNone(verified_meeting_start(records[1:],13,DAY,2,2))
        self.assertIsNone(verified_meeting_start(records,13,DAY,2,3))
    def test_first_race(self):
        self.assertEqual(verified_meeting_start([],13,DAY,1,1),DAY)
        self.assertEqual(meeting_st([],13,DAY,DAY,1),{})
    def test_other_meet_and_future(self):
        rows=[(DAY-dt.timedelta(days=1),race(1)),(DAY,race(1,venue=12)),(DAY,race(2))]
        self.assertEqual(meeting_st(rows,13,DAY,DAY,2),{})
    def test_analysis_integration(self):
        prev=DAY-dt.timedelta(days=1)
        rows=[(prev,race(i)) for i in range(1,13)]
        program=race(2,2)
        result=list(build([(DAY,program)],rows,DAY))[0]
        self.assertEqual(result["entries"][0]["series_st"],
                         dict(average_st=.1,average_rank=1,samples=12,scope="through_previous_day"))
        rows.append((DAY,race(1,2)))
        result=list(build([(DAY,program)],rows,DAY))[0]
        self.assertEqual(result["entries"][0]["series_st"]["samples"],13)
        self.assertEqual(result["entries"][0]["series_st"]["scope"],"before_target_race")
        self.assertEqual(result["entries"][0]["overall"]["starts"],12)
        self.assertIsNone(result["entries"][3]["series_st"])
    def test_postponement_integration(self):
        first=DAY-dt.timedelta(days=2)
        rows=[(first,race(i)) for i in range(1,13)]
        calendar={first:1,DAY:2}
        self.assertEqual(reviewed_meeting_days(rows,13,DAY,1,2,calendar)[0],first)
        result=list(build([(DAY,race(2,2))],rows,DAY,meeting_calendars={13:calendar}))[0]
        self.assertEqual(result["entries"][0]["series_st"]["samples"],12)
        self.assertEqual(result["entries"][0]["series_st"]["scope"],"through_previous_day")
        self.assertIsNone(reviewed_meeting_days(rows[1:],13,DAY,1,2,calendar))
    def test_postponed_without_manual_calendar(self):
        first=DAY-dt.timedelta(days=2)
        rows=[(first,race(i)) for i in range(1,13)]
        result=list(build([(DAY,race(2,2))],rows,DAY))[0]
        self.assertEqual(result["entries"][0]["series_st"]["samples"],12)
        self.assertEqual(result["entries"][0]["series_st"]["scope"],"through_previous_day")
        incomplete=list(build([(DAY,race(2,2))],rows[:-1],DAY))[0]
        self.assertIsNone(incomplete["entries"][0]["series_st"])
    def test_partial_today_prefix(self):
        first=DAY-dt.timedelta(days=2)
        rows=[(first,race(i)) for i in range(1,13)]+[(DAY,race(1,2))]
        result=list(build([(DAY,race(3,2))],rows,DAY))[0]
        self.assertEqual(result["entries"][0]["series_st"]["samples"],13)
        self.assertEqual(result["entries"][0]["series_st"]["scope"],"through_confirmed_prefix")
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            meeting_st([(DAY,race(1)),(DAY,race(1))],13,DAY,DAY,2)

if __name__=="__main__":
    unittest.main()
