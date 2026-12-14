import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import collect_live_results as live

class LiveCycleTest(unittest.TestCase):
    def test_retry_policy(self):
        old = Path.cwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
                day = now.date().isoformat()
                key = day.replace("-", "")
                programs = Path("programs") / key
                programs.mkdir(parents=True)
                Path("data/deadlines").mkdir(parents=True)
                for race in (1, 2):
                    (programs / f"01-{race:02}.json").write_text(json.dumps(dict(venue=1,race=race,date=day)))
                # Freeze clock to avoid testing against actual midnight.
                fixed = dt.datetime.fromisoformat(day + "T12:00:00+09:00")
                Path(f"data/deadlines/{key}.json").write_text(json.dumps(dict(date=day,collected_at=fixed.isoformat(),venues={"1":dict(status="parsed",races={"1":"10:00","2":"10:10"})})))
                args = ["collect",day,"--programs","programs","--due-only"]
                class Clock(dt.datetime):
                    @classmethod
                    def now(cls,tz=None):
                        return fixed
                def response(path, output):
                    return "unconfirmed" if path.stem.endswith("02") else "collected"
                with patch.object(live.dt,"datetime",Clock):
                    with patch.object(sys,"argv",args+["--defer-unconfirmed"]),patch.object(live,"collect",side_effect=response) as collect:
                        live.main()
                        self.assertEqual(collect.call_count,2)
                    with patch.object(sys,"argv",args),patch.object(live,"collect",side_effect=response) as collect:
                        live.main()
                        self.assertEqual(collect.call_count,3)
            finally:
                os.chdir(old)

if __name__ == "__main__":
    unittest.main()
