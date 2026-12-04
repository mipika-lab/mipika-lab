import unittest
from aggregate_qualification_results import aggregate

class AggregateTest(unittest.TestCase):
    def test_all_venues(self):
        for venue in range(1,25):
            with self.subTest(venue=venue):
                day="2026-12-04"
                key=day+"/01"
                rules=dict(venue=venue,reviewed=True,qualification_start=day,qualification_end="2026-12-06",meeting_title="fixture",roster=list(range(5000,5007)),race_scores={key:[10,8,6,4,2,1]},completed_race_keys=[])
                self.assertTrue(all(r["starts"]==0 and r["points"]==0 for r in aggregate(rules,[],day)))
                card=dict(date=day,venue=venue,race=1,meeting_title="fixture",entries=[dict(lane=i+1,registration=str(5000+i),finish=i+1,start_status="normal") for i in range(6)])
                rules["completed_race_keys"]=[key]
                rows=aggregate(rules,[card],day)
                self.assertEqual([r["points"] for r in rows],[10,8,6,4,2,1,0])
                with self.assertRaises(ValueError): aggregate(rules,[card,card],day)
                with self.assertRaises(ValueError): aggregate(rules,[],day)
                card["entries"][0]["start_status"]="F"
                with self.assertRaises(ValueError): aggregate(rules,[card],day)
                rules["reviewed_adjustments"]={key+"/5000":dict(verified=True,points=-5,starts=1,excluded=True)}
                self.assertTrue(aggregate(rules,[card],day)[0]["excluded"])

if __name__=="__main__": unittest.main()
