"""Offline regression: repeated imports in one interpreter preserve per-day reports."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import collect_results

class RepeatedImportTest(unittest.TestCase):
    def test_failure_does_not_prevent_next_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cache=root/"cache"
            cache.mkdir()
            output=root/"results"
            days=[dt.date(2020,1,1),dt.date(2020,1,2)]
            (cache/days[1].strftime("k%y%m%d.lzh")).touch()
            def args(day):
                return ["--start",str(day),"--end",str(day),"--cache",str(cache),"--output",str(output),"--venue","0","--quarantine-incomplete"]
            with patch.object(collect_results,"unpack",return_value=b"fixture"), patch("parse_results.parse",return_value={(1,1):{"venue":1,"race":1}}):
                with self.assertRaises(SystemExit) as exc:
                    collect_results.main(args(days[0]))
                self.assertEqual(exc.exception.code,1)
                collect_results.main(args(days[1]))
                original=(output/"20200102"/"01-01.json").read_bytes()
                collect_results.main(args(days[1])+["--compact-results"])
                compact=(output/"20200102"/"01-01.json").read_bytes()
                self.assertEqual(json.loads(original),json.loads(compact))
                self.assertLess(len(compact),len(original))
            reports=[json.loads((output/f"collection-00-{day}-{day}.json").read_text())[0] for day in days]
            self.assertEqual([r["status"] for r in reports],["failed","parsed"])
            self.assertEqual(reports[1]["races"],1)
            self.assertEqual(json.loads((output/"20200102"/"01-01.json").read_text()),{"venue":1,"race":1})

if __name__=="__main__":
    unittest.main()
