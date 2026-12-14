import datetime as dt
import tempfile
import unittest
from pathlib import Path
from stage_selective_pages import stage
from preview_analysis_dedup import encode,load

class StageTest(unittest.TestCase):
    def test_window_and_legacy(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for day in ("20261211","20261214","20261215"):
                p=root/"data"/"analysis"/day/"13-01.json"
                p.parent.mkdir(parents=True)
                p.write_bytes(encode({"schema_version":1,"date":dt.date.fromisoformat(day).isoformat(),"venue":13,"race":1,"entries":[{"lane":1,"courses":{"1":1},"motor_history":{"usage_history":[]}}]}))
            report=stage(root,dt.date(2026,12,14),2)
            self.assertEqual(report["files"],2)
            self.assertEqual(report["chunks"],2)
            self.assertTrue((root/"data"/"analysis"/"20261214"/"13-01.json").exists())
            self.assertFalse((root/"data"/"analysis-selective"/"20261211").exists())
            self.assertTrue((root/"data"/"analysis-selective"/"20261215"/"13-01.json").exists())
    def test_failure_is_atomic(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            p=root/"data"/"analysis"/"20261214"/"13-01.json"
            p.parent.mkdir(parents=True)
            p.write_text("{}")
            with self.assertRaises(ValueError):stage(root,dt.date(2026,12,14),2)
            self.assertFalse((root/"data"/"analysis-selective").exists())

if __name__=="__main__":unittest.main()
