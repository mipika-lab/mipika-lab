import datetime as dt
import unittest
from select_motor_cycles import select,select_latest,detect
from tempfile import TemporaryDirectory
from pathlib import Path
import json

class SelectionTests(unittest.TestCase):
    def test_dates(self):
        base=dt.date(2026,12,2)
        data={"11":"2026-04-08","16":"2026-12-10"}
        for offset in (0,1,7,8,365):
            expected={"11":"2026-04-08"}
            if offset>=8:expected["16"]="2026-12-10"
            self.assertEqual(select(base+dt.timedelta(days=offset),data,base),expected)
        self.assertEqual(select(base-dt.timedelta(days=1),data,base),{})
    def test_latest_per_venue(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"motor-cycles-reviewed-20261202.json").write_text(json.dumps({"11":"2026-04-08","16":"2025-12-17"}))
            (p/"motor-cycles-reviewed-20261205.json").write_text(json.dumps({"16":"2026-12-05"}))
            (p/"motor-cycles-reviewed-20261206.json").write_text(json.dumps({"16":"2025-12-17"}))
            self.assertEqual(select_latest(dt.date(2026,12,13),p),{"11":"2026-04-08","16":"2026-12-05"})
    def test_fleet_reset(self):
        day=dt.date(2026,12,10);before=day-dt.timedelta(days=4)
        def cards(d,rate,meeting_day):
            return [{"venue":9,"race":r,"date":d.isoformat(),"meeting_day":meeting_day,
                     "entries":[{"lane":i+1,"motor_number":((r-1)*6+i)%45+1,"motor_top2":rate} for i in range(6)]} for r in range(1,13)]
        with TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/before.strftime("%Y%m%d");folder.mkdir()
            for c in cards(before,32.0,5):(folder/f"09-{c['race']:02}.json").write_text(json.dumps(c))
            cycles={9:dt.date(2025,12,22)}
            self.assertEqual(detect(day,cards(day,0,1),cycles,root),{9:day})
            self.assertEqual(detect(day,cards(day,0,2),cycles,root),{})
            self.assertEqual(detect(day,cards(day,0,1)[:-1],cycles,root),{})
            self.assertEqual(detect(day,cards(day,1,1),cycles,root),{})
            self.assertEqual(detect(day,cards(day,0,1),{9:day},root),{})
            (folder/"09-12.json").unlink()
            self.assertEqual(detect(day,cards(day,0,1),cycles,root),{})
if __name__=="__main__":
    unittest.main()
