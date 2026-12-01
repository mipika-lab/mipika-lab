import unittest
from datetime import datetime,timedelta
from copy import deepcopy
from update_qualification_once import update_once
from build_qualification_feed import JST

class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,1,12,0,tzinfo=JST)
        self.meeting="13:2026-11-29"
        self.expected=dict(meeting_id=self.meeting,date="2026-12-01",verified=True,result_key="20261201-13-2",cumulative_starts={"5264":4,"5001":6},cumulative_points={"5264":22,"5001":36})
        self.review=dict(meeting_id=self.meeting,date="2026-12-01",venue=13,phase="qualification_active",complete=True,rules_verified=True,eligibility={"5264":True,"5001":True},slots=1,favorite_remaining=1,favorite_score_tables=[[10,8,6,4,2,1]],favorite_remaining_race_types=["normal"],rules=dict(meeting_id=self.meeting,venue=13,reviewed=True,source_url="https://boatrace-amagasaki.jp/test.pdf",qualification_start="2026-11-29",qualification_end="2026-12-01",slots=1,score_tables={"normal":[10,8,6,4,2,1]}))
        self.parsed=dict(source="official_amagasaki_saved_html",venue=13,meeting_id=self.meeting,data_date="2026-12-01",phase="unverified",rows=[dict(registration=5264,points=22,starts=4),dict(registration=5001,points=36,starts=6)])
        self.state={}
        self.saved=[]
        self.calls=0
    def collect(self):
        self.calls+=1
        return dict(parsed=deepcopy(self.parsed),observed_at=self.now.isoformat())
    def run_update(self,**kw):
        args=dict(expected=self.expected,review=self.review,state=self.state,now=self.now,collect=self.collect,save=self.saved.append)
        return update_once(**(args|kw))
    def test_success_and_duplicate(self):
        self.assertEqual(self.run_update(),"updated")
        self.assertEqual(self.saved[0]["rows"][0]["points"],22)
        self.now+=timedelta(minutes=1)
        self.assertEqual(self.run_update(),"not_due")
        self.assertEqual(self.calls,1)
    def test_delayed_starts_then_retry(self):
        self.parsed["rows"][0]["starts"]=3
        self.assertEqual(self.run_update(),"awaiting_standings")
        self.assertFalse(self.saved)
        self.assertNotIn("last_success",self.state)
        self.parsed["rows"][0]["starts"]=4
        self.now+=timedelta(seconds=59)
        self.assertEqual(self.run_update(),"not_due")
        self.now+=timedelta(seconds=1)
        self.assertEqual(self.run_update(),"updated")
    def test_delayed_points(self):
        self.parsed["rows"][0]["points"]=20
        self.assertEqual(self.run_update(),"awaiting_verified_points")
        self.assertFalse(self.saved)
    def test_unverified(self):
        self.expected["verified"]=False
        self.assertEqual(self.run_update(),"unverified_result")
        self.assertEqual(self.calls,0)
    def test_inactive(self):
        self.review["phase"]="qualification_finished"
        self.assertEqual(self.run_update(),"not_due")
        self.assertEqual(self.calls,0)
    def test_save_failure(self):
        def fail(feed): raise OSError("disk error")
        with self.assertRaises(OSError): self.run_update(save=fail)
        self.assertNotIn("last_success",self.state)
        self.now+=timedelta(minutes=1)
        self.assertEqual(self.run_update(),"updated")
    def test_collection_failure(self):
        def fail(): raise OSError("network error")
        with self.assertRaises(OSError): self.run_update(collect=fail)
        self.assertNotIn("last_success",self.state)
        self.assertEqual(self.run_update(),"not_due")
    def test_wrong_meeting(self):
        self.parsed["meeting_id"]="other"
        self.assertEqual(self.run_update(),"awaiting_standings")
        self.assertFalse(self.saved)

if __name__=="__main__": unittest.main(verbosity=2)
