import unittest
from datetime import datetime,timedelta,timezone
from qualification_refresh import refresh_due

class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,1,3,tzinfo=timezone.utc)
        self.args=dict(active=True,meeting_id="13:2026-12-01",result_key="2R",last_success=None,last_attempt=None,now=self.now)
    def due(self,**kw): return refresh_due(**(self.args|kw))
    def test_new_result(self): self.assertTrue(self.due())
    def test_duplicate(self): self.assertFalse(self.due(last_success=dict(meeting_id=self.args["meeting_id"],result_key="2R")))
    def test_new_result_after_success(self): self.assertTrue(self.due(last_success=dict(meeting_id=self.args["meeting_id"],result_key="1R")))
    def test_retry_cooldown(self):
        self.assertFalse(self.due(last_attempt={"observed_at":(self.now-timedelta(seconds=59)).isoformat()}))
        self.assertTrue(self.due(last_attempt={"observed_at":(self.now-timedelta(seconds=60)).isoformat()}))
    def test_inactive(self): self.assertFalse(self.due(active=False))
    def test_missing_result(self): self.assertFalse(self.due(result_key=None))
    def test_other_meeting(self): self.assertTrue(self.due(last_success=dict(meeting_id="other",result_key="2R")))
if __name__=="__main__": unittest.main(verbosity=2)
