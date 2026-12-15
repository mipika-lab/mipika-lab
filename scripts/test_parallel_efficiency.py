import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from publish_ai_predictions import build
from run_live_ai_prediction import prepare_history
from collect_race_conditions import select_targets,JST

class EfficiencyTests(unittest.TestCase):
    def test_published_predictions_are_not_opened(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            p=root/"20261215"/"01-01.json"
            p.parent.mkdir()
            p.write_text("{}")
            with patch.object(Path,"read_text",side_effect=AssertionError("unnecessary read")):
                self.assertEqual(build(root,root,"2026-12-15",exclude={(1,1)},judge_results=False)["predictions"],[])
    def test_live_cycle_selection(self):
        with tempfile.TemporaryDirectory() as t:
            import os
            old=Path.cwd()
            try:
                os.chdir(t)
                p=Path("config/motor-cycles-reviewed-20261202.json")
                p.parent.mkdir()
                p.write_text(json.dumps({"16":"2025-12-17","13":"2026-04-17"}))
                (p.parent/"motor-cycles-reviewed-20261215.json").write_text(json.dumps({"16":"2026-12-10"}))
                _,cycles,_,_=prepare_history(dt.date(2026,12,15),Path("missing"),p)
                self.assertEqual(cycles,{"16":"2026-12-10","13":"2026-04-17"})
            finally:os.chdir(old)
    def test_exhibition_phase_does_not_read_optional_original(self):
        row={"venue":12,"race":1,"status":"scheduled","deadline":"12:10"}
        now=dt.datetime(2026,12,15,12,tzinfo=JST)
        with patch("collect_race_conditions.exhibition_status",return_value="complete") as check,patch("collect_race_conditions.original_pending",side_effect=AssertionError("unnecessary read")):
            self.assertEqual(select_targets([row],"2026-12-15",now,weather=False,include_original=False),[])
            check.assert_called_once()
if __name__=="__main__":unittest.main()
