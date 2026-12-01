import unittest
from parse_results import parse

class LateStartTest(unittest.TestCase):
    def test_late_and_absent(self):
        header = ["08KBGN", "第 2 日  2026/11/18", "7R 予選 H1800m 晴 風 北 1m 波 1cm", "スタートタイミング レースタイム 逃げ"]
        rows = ["L0 1 4001 選手甲 31 17 6.63 L . . .",
                "L1 2 4002 選手乙 40 11 6.76 L . . .",
                "K0 3 4003 選手丙 34 54 K . K . . .",
                "01 4 4004 選手丁 35 55 6.70 4 0.10 1.49.0",
                "02 5 4005 選手戊 36 56 6.71 5 0.20 1.50.0",
                "03 6 4006 選手己 37 57 6.72 6 0.30 1.51.0"]
        record = parse("\n".join(header+rows+["08KEND"]).encode("cp932"),"2026-11-18")[8,7]
        self.assertEqual(record["meeting_day"],2)
        self.assertEqual(len(record["entries"]),6)
        for e in record["entries"][:2]:
            self.assertEqual(e["start_status"],"L")
            self.assertIsNone(e["st"])
            self.assertIsNone(e["course"])
            self.assertIsNotNone(e["exhibition_time"])
        self.assertEqual(record["entries"][2]["start_status"],"absent")

if __name__=="__main__":
    unittest.main()
