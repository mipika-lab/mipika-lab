import datetime as dt
import unittest
from unittest.mock import patch
from fetch_motor_cycles import refresh, extract

class Tests(unittest.TestCase):
    def test_partial_parallel_refresh(self):
        sources={1:("ok",),2:("missing",),3:("future",),4:("ok","conflict")}
        pages={"ok":"現モーターの使用開始：2026年4月9日","missing":"使用開始日の表示なし","future":"現モーターの使用開始：2027年1月1日","conflict":"現モーターの使用開始：2026年4月10日"}
        with patch("fetch_motor_cycles.SOURCES",sources):
            good,bad=refresh(dt.date(2026,12,2),pages.__getitem__)
        self.assertEqual(good,{"1":"2026-04-09"})
        self.assertEqual(set(bad),{"2","3","4"})
    def test_conflicting_dates(self):
        with self.assertRaises(ValueError):
            extract("現モーターの使用開始：2026年4月9日 現モーターの使用開始：2026年4月10日")
    def test_marugame_motor_not_boat_or_report_date(self):
        self.assertEqual(extract("モーター使用開始：2026/9/17 データ：2026/12/9時点 ボート使用開始：2026/6/25"),dt.date(2026,9,17))
        with self.assertRaises(ValueError):
            extract("ボート使用開始：2026/6/25 データ：2026/12/9時点")
    def test_conflicting_formats(self):
        with self.assertRaises(ValueError):
            extract("現モーターの使用開始：2026年9月17日 モーター使用開始：2026/12/10")
if __name__=="__main__":
    unittest.main()
