import unittest
from collect_fl_pdf_evidence import pdf_link,parse_fukuoka,parse_tsu
class TestPDF(unittest.TestCase):
    def test_date(self):
        html='<a href="/uploads/syussou_pdf/honjyo/20261214_22_1.pdf?d=1">出走表</a>'
        self.assertIn("20261214",pdf_link(html,22,"2026-12-14"))
        with self.assertRaises(FileNotFoundError):pdf_link(html,22,"2026-12-15")
        duplicate=html+html.replace("?d=1","?d=2")
        self.assertIn("20261214_22_1.pdf",pdf_link(duplicate,22,"2026-12-14"))
    def test_fukuoka(self):
        r=parse_fukuoka(["Ｆ・Ｌ未消化選手","◎３０日間","３８４３ 上之 晃弘"])
        self.assertEqual(r,[dict(registration="3843",days=30,kind=None,incident_count=None)])
    def test_fukuoka_unexpected(self):
        with self.assertRaises(ValueError):parse_fukuoka(["Ｆ・Ｌ未消化選手","◎３０日間","不明"])
    def test_tsu(self):
        r=parse_tsu("※Ｆ・Ｌ休み未消化 … 前検日時点\n B1 3772 一柳 和孝 埼玉 5.19   A2 4793 金子 萌 静岡 6.20 30日\n B1 5123 福山 恵里奈 山口 4.18 30日")
        self.assertEqual([(x["registration"],x["days"]) for x in r],[("4793",30),("5123",30)])
    def test_tsu_wrong_basis(self):
        with self.assertRaises(ValueError):parse_tsu("A2 4793 金子 萌 6.20 30日")
if __name__=="__main__":unittest.main()
