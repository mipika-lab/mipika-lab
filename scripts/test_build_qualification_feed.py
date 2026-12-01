import unittest
from datetime import datetime
from copy import deepcopy
from build_qualification_feed import build_feed,JST

class FeedTest(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,1,12,0,tzinfo=JST)
        self.parsed={"source":"official_amagasaki_saved_html","venue":13,"data_date":"2026-12-01","phase":"unverified","meeting_id":"synthetic-test","rows":[{"registration":5264,"points":22,"starts":4},{"registration":5001,"points":36,"starts":6}]}
        self.review={"date":"2026-12-01","venue":13,"meeting_id":"synthetic-test","phase":"qualification_active","complete":True,"rules_verified":True,"observed_at":self.now.isoformat(),"eligibility":{"5264":True,"5001":True},"slots":1,"favorite_remaining":2,"favorite_score_tables":[[10,8,6,4,2,1]]*2}
        self.review["rules"]={"meeting_id":"synthetic-test","venue":13,"reviewed":True,"source_url":"https://boatrace-amagasaki.jp/test.pdf","qualification_start":"2026-11-29","qualification_end":"2026-12-01","slots":1,"score_tables":{"normal":[10,8,6,4,2,1],"special":[11,9,7,5,4,3]}}
        self.review["favorite_remaining_race_types"]=["normal","normal"]
    def test_mixed_scores(self):
        self.review["favorite_remaining_race_types"]=["normal","special"]
        self.review["favorite_score_tables"]=[[10,8,6,4,2,1],[11,9,7,5,4,3]]
        self.assertEqual(build_feed(self.parsed,self.review,self.now)["favorite_score_tables"],self.review["favorite_score_tables"])
    def test_wrong_source_meeting(self):
        self.parsed["meeting_id"]="different-meeting"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_missing_source_meeting(self):
        del self.parsed["meeting_id"]
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_wrong_meeting(self):
        self.review["rules"]["meeting_id"]="other"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_unknown_race_type(self):
        self.review["favorite_remaining_race_types"]=["unknown","normal"]
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_missing_review(self):
        del self.review["rules"]
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_outside_period(self):
        self.review["rules"]["qualification_end"]="2026-11-30"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_valid(self):
        d=build_feed(self.parsed,self.review,self.now)
        self.assertEqual(d["rows"][0]["points"],22)
        self.assertEqual(d["favorite_remaining"],2)
    def test_final(self):
        self.parsed["phase"]="qualification_finished"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_stale(self):
        self.review["observed_at"]="2026-12-01T11:54:00+09:00"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_rules(self):
        self.review["rules_verified"]=False
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_roster(self):
        del self.review["eligibility"]["5001"]
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_excluded(self):
        self.review["eligibility"]["5264"]=False
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_other_date(self):
        self.parsed["data_date"]="2026-11-30"
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_invalid_slots(self):
        self.review["slots"]=3
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
    def test_invalid_tables(self):
        self.review["favorite_score_tables"]=[]
        with self.assertRaises(ValueError): build_feed(self.parsed,self.review,self.now)
if __name__=="__main__": unittest.main(verbosity=2)
