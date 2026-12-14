import unittest
from pathlib import Path
from unittest.mock import patch
import tempfile
from probe_official_pointcharts import capture

class Redirect:
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def geturl(self): return "https://www.boatrace.jp/owpc/pc/race/pointchart?hd=20261214&jcd=13&rno=2"
    def read(self,*args): raise AssertionError("must reject wrong race before reading")

class QualificationIsolation(unittest.TestCase):
    def test_wrong_race_redirect(self):
        with tempfile.TemporaryDirectory() as root, patch("probe_official_pointcharts.urlopen",return_value=Redirect()):
            row=capture(dict(date="2026-12-14",venue=13,race=1),Path(root))
            self.assertEqual(row["status"],"error")
            self.assertEqual(row["error"],"unexpected redirect")
    def test_independent_steps(self):
        workflow=Path(".github/workflows/qualification-validation.yml").read_text()
        for name in ("Probe today's active venues","Probe official pointcharts across active venues","Stage official pointcharts","Detect roster changes independently"):
            step=workflow.split("      - name: "+name,1)[1].split("\n      - ",1)[0]
            self.assertIn("continue-on-error: true",step)
            self.assertIn("timeout-minutes:",step)
        self.assertIn("Publish verified rate-only feeds",workflow)
if __name__=="__main__":
    unittest.main()
