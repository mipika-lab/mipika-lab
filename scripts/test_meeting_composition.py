import datetime as dt
import unittest
from meeting_composition import meeting_compositions

class MeetingCompositionTests(unittest.TestCase):
    def test_mixed_across_days_and_no_future(self):
        day=dt.date(2026,11,1)
        def race(n,reg):
            return dict(venue=1,race=1,meeting_day=n,meeting_title="test",entries=[dict(registration=reg)])
        races=[(day,race(1,1000)),(day+dt.timedelta(days=1),race(2,2000))]
        roster={"1000":2,"2000":1}
        self.assertEqual(list(meeting_compositions(races,roster,day+dt.timedelta(days=1)).values()),["unknown"])
        self.assertEqual(set(meeting_compositions(races,roster,day+dt.timedelta(days=2)).values()),{"mixed"})
    def test_missing_labels(self):
        day=dt.date(2026,11,1)
        self.assertEqual(meeting_compositions([(day,{"venue":1,"race":1,"entries":[]})],{},day+dt.timedelta(days=1)),{(day,1,1):"unknown"})

    def test_missing_labels_mixed_day(self):
        day=dt.date(2026,11,1)
        rows=[(day,dict(venue=1,race=i,entries=[dict(registration=reg)])) for i,reg in [(1,1000),(2,2000)]]
        self.assertEqual(set(meeting_compositions(rows,{"1000":1,"2000":2},day+dt.timedelta(days=1)).values()),{"mixed"})

    def test_complete_single_sex_days_and_unknown_roster(self):
        day=dt.date(2026,11,1)
        rows=[(day,dict(venue=1,race=i,entries=[dict(registration=1000)])) for i in range(1,13)]
        for sex,label in [(1,"men_observed_day"),(2,"women_observed_day")]:
            self.assertEqual(set(meeting_compositions(rows,{"1000":sex},day+dt.timedelta(days=1)).values()),{label})
        self.assertEqual(set(meeting_compositions(rows,{},day+dt.timedelta(days=1)).values()),{"unknown"})
        self.assertEqual(set(meeting_compositions(rows[:-1],{"1000":2},day+dt.timedelta(days=1)).values()),{"unknown"})

    def test_adjacent_title_without_day_label_and_new_meeting(self):
        day=dt.date(2026,11,1)
        def row(i,reg,title,number=None):
            return (day+dt.timedelta(days=i),dict(venue=1,race=1,meeting_title=title,meeting_day=number,entries=[dict(registration=reg)]))
        races=[row(0,1000,"A"),row(1,2000,"A"),row(2,1000,"A",1),row(3,2000,"B")]
        result=meeting_compositions(races,{"1000":1,"2000":2},day+dt.timedelta(days=4))
        self.assertEqual(list(result.values()),["mixed","mixed","unknown","unknown"])

    def test_reviewed_program_completes_partial_results(self):
        day=dt.date(2026,1,11)
        r=dict(venue=5,race=1,meeting_title="ヴィーナスシリーズ第19戦是政プリンセスカップ",entries=[dict(registration=1000)])
        self.assertEqual(meeting_compositions([(day,r)],{"1000":2},day+dt.timedelta(days=1))[(day,5,1)],"women_observed_day")
        self.assertEqual(meeting_compositions([(day,r)],{"1000":1},day+dt.timedelta(days=1))[(day,5,1)],"unknown")
        self.assertEqual(meeting_compositions([(day,dict(r,meeting_title="different"))],{"1000":2},day+dt.timedelta(days=1))[(day,5,1)],"unknown")

if __name__=="__main__":
    unittest.main()
