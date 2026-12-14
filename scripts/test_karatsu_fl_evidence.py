import unittest
import datetime as dt
from collect_karatsu_fl_evidence import parse,JST
HTML="""<h4>事故率</h4><p>該当選手のデータがありません</p>
<h4>フライング・出遅れ休み未消化選手</h4><p>集計期間：2026/12/16 ～ 2027/03/16</p>
<table><tr><th>登番 / 級別<br>選手名</th><th>支部</th><th>F・L 休み期間</th><th>日数</th></tr>
<tr><td>4710 / A2<br>福田 宗平</td><td>大阪</td><td>2026/12/16<br>～ 2027/01/14</td><td>30</td></tr>
<tr><td>5492 / B2<br>松永 隼ノ助</td><td>福岡</td><td>2027/01/02<br>～ 2027/02/05</td><td>35</td></tr></table>
<h4>誕生日</h4><table><tr><td>1234</td></tr></table>"""
NOW=dt.datetime(2026,12,14,15,tzinfo=JST)
class TestKaratsu(unittest.TestCase):
    def test_positive_periods_not_counts(self):
        d=parse(HTML,NOW)
        self.assertEqual([r["registration"] for r in d["rows"]],["4710","5492"])
        self.assertEqual([r["days"] for r in d["rows"]],[30,35])
        self.assertFalse(d["complete"])
        self.assertTrue(all(r["kind"] is None and r["incident_count"] is None for r in d["rows"]))
    def test_bad_duration(self):
        with self.assertRaises(ValueError):parse(HTML.replace(">35<",">30<"),NOW)
    def test_missing_scope(self):
        with self.assertRaises(ValueError):parse(HTML.replace("集計期間","期間"),NOW)
    def test_no_section(self):
        with self.assertRaises(ValueError):parse(HTML.replace("フライング・出遅れ休み未消化選手","別情報"),NOW)
    def test_empty_not_zero(self):
        with self.assertRaises(ValueError):parse("<h4>フライング・出遅れ休み未消化選手</h4><p>集計期間：2026/12/16 ～ 2027/03/16</p>",NOW)
if __name__=="__main__":unittest.main()
