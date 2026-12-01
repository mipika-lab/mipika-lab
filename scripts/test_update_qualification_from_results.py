import unittest
from unittest.mock import patch
from datetime import datetime,timezone
from copy import deepcopy
from update_qualification_from_results import update_from_results

class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.candidate=dict(meeting_id="13:2026-12-01",date="2026-12-01",result_key="2026-12-01:01",cumulative_starts={"5264":1},cumulative_points={"5264":10},verified=False)
        self.attestation=dict(deepcopy(self.candidate),reviewed=True,source="synthetic independently reviewed record")
        self.args=dict(root=".local/results",manifest={"venue":13},attestation=self.attestation,review={"venue":13},state={},now=datetime(2026,12,1,3,tzinfo=timezone.utc),collect=lambda:None,save=lambda x:None)
    def check(self,expected):
        with patch("update_qualification_from_results.load_totals",return_value=self.candidate),patch("update_qualification_from_results.update_once",return_value="updated") as update:
            self.assertEqual(update_from_results(**self.args),expected)
            if expected=="updated":
                update.assert_called_once()
                self.assertTrue(update.call_args.kwargs["expected"]["verified"])
                self.assertFalse(self.candidate["verified"])
            else:
                update.assert_not_called()
    def test_matching(self): self.check("updated")
    def test_unreviewed(self):
        self.attestation["reviewed"]=False
        self.check("unverified_result")
    def test_missing_source(self):
        self.attestation["source"]=""
        self.check("unverified_result")
    def test_points_mismatch(self):
        self.attestation["cumulative_points"]["5264"]=8
        self.check("unverified_result")
    def test_starts_mismatch(self):
        self.attestation["cumulative_starts"]["5264"]=2
        self.check("unverified_result")
    def test_identity_mismatch(self):
        for key in ("meeting_id","date","result_key"):
            with self.subTest(key=key):
                old=self.attestation[key]
                self.attestation[key]="other"
                self.check("unverified_result")
                self.attestation[key]=old
    def test_venue_mismatch(self):
        self.args["review"]["venue"]=14
        self.check("unverified_result")
if __name__=="__main__": unittest.main(verbosity=2)
