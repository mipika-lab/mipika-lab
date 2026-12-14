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
                    Path(f"data/deadlines/{key}.json").write_text(json.dumps(dict(date=day,collected_at=(fixed-dt.timedelta(minutes=8)).isoformat(),venues={"1":dict(status="parsed",races={"1":"11:40","2":"11:50"})})))
                    with patch.object(sys,"argv",args+["--defer-unconfirmed","--cycle-snapshot"]),patch.object(live,"collect",return_value="collected") as collect:
                        live.main()
                        self.assertEqual(collect.call_count,1)
                        self.assertEqual(collect.call_args.args[0].name,"01-01.json")
                    with patch.object(sys,"argv",args),patch.object(live,"collect") as collect:
                        with self.assertRaises(SystemExit): live.main()
                        collect.assert_not_called()
            finally:
                os.chdir(old)

class BudgetTest(unittest.TestCase):
    def test_budget_keeps_completed_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            day="2026-12-14"
            programs=root/"20261214"
            programs.mkdir()
            for race in range(1,5):
                (programs/f"01-{race:02}.json").write_text("{}")
            args=["collect",day,"--programs",str(root),"--defer-unconfirmed","--budget","60"]
            with patch.object(sys,"argv",args),patch.object(live,"collect",return_value="collected") as fetch,patch.object(live.time,"monotonic",side_effect=[0,0,61]):
                live.main()
            self.assertEqual(fetch.call_count,2)

class RestoredResultTest(unittest.TestCase):
    def test_verified_cache_reused_and_wrong_roster_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            day="2026-12-14"
            entries=[dict(lane=i,registration=str(4000+i)) for i in range(1,7)]
            program=dict(date=day,venue=1,race=1,entries=entries)
            card=root/"01-01.json"
            card.write_text(json.dumps(program))
            output=root/"results"
            dest=output/"20261214"/card.name
            dest.parent.mkdir(parents=True)
            cached=dict(program,source_url="https://www.boatrace.jp/owpc/pc/race/raceresult?hd=20261214&jcd=01&rno=1",trifecta=dict(status="established",combination="1-2-3",payout=1000))
            dest.write_text(json.dumps(cached))
            with patch.object(live,"urlopen") as fetch:
                self.assertEqual(live.collect(card,output),"existing")
                fetch.assert_not_called()
            cached["entries"][0]["registration"]="9999"
            dest.write_text(json.dumps(cached))
            with patch.object(live,"urlopen",side_effect=OSError("offline")) as fetch:
                self.assertEqual(live.collect(card,output),"unconfirmed")
                fetch.assert_called_once()
                self.assertFalse(dest.exists())

if __name__ == "__main__":
    unittest.main()
