"""Offline integration fixture: synthetic HTML, not a captured official page."""
import unittest
from collect_exhibition import parse, parse_start_order

class ExhibitionTest(unittest.TestCase):
    def setUp(self):
        self.program={"entries":[dict(lane=i,registration=str(5000+i),motor_number=20+i) for i in range(1,7)]}
        rows="".join(f'<tr><td>{i}</td><td></td><td><a href="?toban={5000+i}">選手</a></td><td></td><td>6.8{i}</td><td></td></tr>' for i in range(1,7))
        start="".join(f'<tr><td><span class="table1_boatImage1Number">{i}</span></td></tr>' for i in [1,6,2,3,4,5])
        self.html=f'<table><thead><tr><th>ボートレーサー</th><th>展示タイム</th></tr></thead><tbody>{rows}</tbody></table><table><thead><tr><th>進入</th><th>ST</th></tr></thead><tbody>{start}</tbody></table>'
    def test_identity_and_times(self):
        rows=parse(self.html,self.program)
        self.assertEqual(len(rows),6)
        for row in rows:
            i=row["lane"]
            self.assertEqual(row["registration"],str(5000+i))
            self.assertEqual(row["motor_number"],20+i)
            self.assertAlmostEqual(row["exhibition_time"],6.8+i/100)
    def test_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            parse(self.html.replace("toban=5001","toban=9999"),self.program)
    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):
            parse(self.html.replace("6.81","—"),self.program)
    def test_entry_order_only(self):
        self.assertEqual(parse_start_order(self.html),dict(status="order_only",order=[1,6,2,3,4,5],slow_count=None))
    def test_unknown_order(self):
        self.assertEqual(parse_start_order("<html></html>")["status"],"unverified")

if __name__=="__main__":
    unittest.main(verbosity=2)
