import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from audit_all_venues import audit

class CoverageTest(unittest.TestCase):
    def test_all_venues_and_unknown_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=audit(tmp,"2026-12-01")
            self.assertEqual(len(report["venues"]),24)
            self.assertFalse(report["venues"][0]["schedule_known"])
            self.assertIsNone(report["venues"][0]["datasets"]["programs"]["missing_expected"])

    def test_expected_cancelled_and_wrong_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            day="2026-12-01"
            def write(path,d):
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(d),encoding="utf-8")
            write(root/"deadlines/20261201.json",{"date":day,"venues":{"13":{"status":"parsed","races":{"1":"10:30","2":"11:00","3":"11:30"},"cancelled_races":[3]}}})
            write(root/"programs/20261201/13-01.json",{"date":day,"venue":13,"race":1})
            write(root/"programs/20261201/13-02.json",{"date":day,"venue":14,"race":2})
            v=audit(root,day)["venues"][12]
            self.assertEqual(v["expected_races"],[1,2])
            self.assertEqual(v["datasets"]["programs"],{"identity_matched":[1],"invalid":[2],"missing_expected":[2]})

if __name__=="__main__": unittest.main()
