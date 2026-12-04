import unittest
from collect_wakamatsu_tide import parse_cover,pdf_link
DAY="2026-12-02"
COVER="12 月 2 日\n令 和   8\n 年 度\n電話投票 若松コード 20＃\n小潮\n満潮       16時52分\n干潮       23時08分"
class Test(unittest.TestCase):
    def test_cover(self):
        p=parse_cover(COVER,DAY)
        self.assertEqual(p["tide_type"],"小潮")
        self.assertEqual([e["at"] for e in p["extrema"]],[DAY+"T16:52:00+09:00",DAY+"T23:08:00+09:00"])
    def test_december4_cover_variants(self):
        day="2026-12-04"
        base="12 月 4 日\n電話投票 若松コード 20＃\n若潮\n"
        expected={"high":day+"T18:47:00+09:00","low":day+"T12:28:00+09:00"}
        for era in ("令 和 8\n年 度","8\n\n令 和\n年 度"):
            for tide in ("満 潮 18時47分\n干 潮 12時28分","満潮\n干潮\n18時47分\n12時28分"):
                p=parse_cover(base+era+"\n"+tide,day)
                self.assertIsNotNone(p)
                self.assertEqual({e["kind"]:e["at"] for e in p["extrema"]},expected)
                self.assertIsNone(parse_cover(base+era+"\n"+tide,"2027-12-04"))
    def test_fullwidth(self):
        self.assertIsNotNone(parse_cover(COVER.replace("16時52分","１６時５２分").replace("20＃","２０＃"),DAY))
    def test_reject(self):
        self.assertIsNone(parse_cover(COVER,"2026-12-03"))
        self.assertIsNone(parse_cover(COVER,"2027-12-02"))
        self.assertIsNone(parse_cover(COVER.replace("23時08分","25時08分"),DAY))
        self.assertIsNone(parse_cover(COVER+"\n満潮 15時34分",DAY))
    def test_verified_link(self):
        self.assertEqual(pdf_link('<a href="/uploads/cdn/pdf/syussou/20_20261202_1.pdf?d=20261201213554">表紙</a>',DAY),"https://www.wmb.jp/uploads/cdn/pdf/syussou/20_20261202_1.pdf?d=20261201213554")
    def test_link(self):
        self.assertEqual(pdf_link('<a href="/pdf/20_20261202_1.pdf">表紙</a>',DAY),"https://www.wmb.jp/pdf/20_20261202_1.pdf")
        self.assertIsNone(pdf_link('<a href="https://example.com/20_20261202_1.pdf">表紙</a>',DAY))
        self.assertIsNone(pdf_link('<a href="/pdf/20_20261201_1.pdf">表紙</a>',DAY))
if __name__=="__main__":unittest.main()
