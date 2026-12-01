import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from run_daily_local import run_today

class DailyRunnerTest(unittest.TestCase):
    def test_cached_archives_import_before_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            now=dt.datetime(2026,12,1,6,tzinfo=dt.timezone(dt.timedelta(hours=9)))
            b=root/"b-archives"/"b261201.lzh"
            b.parent.mkdir()
            b.touch()
            cache=root/"k-archives"
            cache.mkdir()
            for name in ("k261130.lzh","k261201.lzh"):
                (cache/name).touch()
            record=dict(date="2026-11-30",venue=13,race=1,meeting_day=4)
            def build(source,day,root,cycles):
                self.assertEqual(json.loads((root/"results/20261130/13-01.json").read_text()),record)
                self.assertFalse((root/"results/20261201").exists())
                entries=[dict(lane=i,registration=str(5000+i),motor_number=i) for i in range(1,7)]
                program=dict(schema_version=1,date=day.isoformat(),venue=13,race=1,entries=entries)
                analysis=dict(program,history_end_exclusive=day.isoformat(),course_basis="scheduled_lane_not_actual_entry")
                for folder,payload in (("programs",program),("analysis",analysis)):
                    target=root/folder/day.strftime("%Y%m%d")/"13-01.json"
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_text(json.dumps(payload),encoding="utf-8")
                return {"analysis_races":1}
            with patch("run_daily_local.acquire",return_value=b), patch("run_daily_local.unpack",return_value=b"x"), patch("run_daily_local.parse_results",return_value={(13,1):record}), patch("run_daily_local.run",side_effect=build), patch("run_daily_local.acquire_results") as download:
                result=run_today(root,now)
                download.assert_not_called()
            self.assertEqual(result["imported_result_dates"],["2026-11-30"])
            self.assertEqual(result["status"],"local_build_complete")
    def test_missing_program_is_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            result=run_today(Path(directory),dt.datetime(2026,12,1,tzinfo=dt.timezone.utc))
            self.assertEqual(result["status"],"archive_not_cached")

if __name__=="__main__":
    unittest.main()
