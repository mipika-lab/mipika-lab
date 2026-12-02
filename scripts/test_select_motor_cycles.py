import datetime as dt
import unittest
from select_motor_cycles import select,select_latest
from tempfile import TemporaryDirectory
from pathlib import Path
import json

class SelectionTests(unittest.TestCase):
    def test_dates(self):
        base=dt.date(2026,12,2)
        data={"11":"2026-04-08","16":"2026-12-10"}
        for offset in (0,1,7):
            self.assertEqual(select(base+dt.timedelta(days=offset),data,base),{"11":"2026-04-08"})
        for offset in (-1,8,365):
            self.assertEqual(select(base+dt.timedelta(days=offset),data,base),{})
    def test_latest_per_venue(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"motor-cycles-reviewed-20261202.json").write_text(json.dumps({"11":"2026-04-08","16":"2025-12-17"}))
            (p/"motor-cycles-reviewed-20261205.json").write_text(json.dumps({"16":"2026-12-05"}))
            self.assertEqual(select_latest(dt.date(2026,12,5),p),{"11":"2026-04-08","16":"2026-12-05"})
            self.assertEqual(select_latest(dt.date(2026,12,10),p),{"16":"2026-12-05"})
            self.assertEqual(select_latest(dt.date(2026,12,13),p),{})
if __name__=="__main__":
    unittest.main()
