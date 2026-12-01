import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from run_qualification_update import run_once,atomic_write,read

class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"run"
        self.args=dict(root=self.root,results=self.root/"results",manifest={},attestation={},review={})
    def test_dry_run(self):
        with patch("run_qualification_update.acquire") as acquire:
            self.assertEqual(run_once(**self.args),"dry_run")
            acquire.assert_not_called()
        self.assertFalse(self.root.exists())
    def test_lock(self):
        self.root.mkdir()
        (self.root/"qualification.lock").touch()
        self.assertEqual(run_once(**self.args,allow_download=True),"locked")
    def test_state_and_save(self):
        def fake(**kw):
            kw["state"]["last_attempt"]={"observed_at":"2026-12-01T12:00:00+09:00"}
            kw["save"]({"date":"2026-12-01","meeting_id":"synthetic","observed_at":"2026-12-01T12:00:01+09:00"})
            self.assertIsNotNone(kw["clock"]())
            return "updated"
        with patch("run_qualification_update.update_from_results",side_effect=fake):
            self.assertEqual(run_once(**self.args,allow_download=True),"updated")
        self.assertIn("last_attempt",read(self.root/"qualification-state.json"))
        self.assertTrue((self.root/"qualification/20261201.json").exists())
        self.assertFalse((self.root/"qualification.lock").exists())
    def test_failure_cleanup(self):
        def fail(**kw):
            kw["state"]["last_attempt"]={"observed_at":"2026-12-01T12:00:00+09:00"}
            raise OSError("synthetic network error")
        with patch("run_qualification_update.update_from_results",side_effect=fail):
            with self.assertRaises(OSError): run_once(**self.args,allow_download=True)
        self.assertIn("last_attempt",read(self.root/"qualification-state.json"))
        self.assertFalse((self.root/"qualification.lock").exists())
if __name__=="__main__": unittest.main(verbosity=2)
