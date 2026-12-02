import unittest
from parse_official_tide import parse_table
def table(*cells):
    return "<table><tr>"+"".join("<td>"+x+"</td>" for x in cells)+"</tr></table>"
class Test(unittest.TestCase):
    def test_omura(self):
        r=parse_table(table("12月3日","初日","11:57","18:32","長潮"),24,"2026-12-03")
        self.assertEqual(r["tide_type"],"長潮")
        self.assertIsNone(r["extrema"][0]["height_cm"])
    def test_shimonoseki(self):
        r=parse_table(table("2026/12/02","22:20","1.30m","15:44","2.96m"),19,"2026-12-02")
        self.assertEqual([x["height_cm"] for x in r["extrema"]],[130,296])
    def test_naruto(self):
        r=parse_table(table("11/27<span>金</span>","中潮","13:50","09:30"),14,"2026-11-27")
        self.assertEqual(r["extrema"][1]["at"],"2026-11-27T09:30:00+09:00")
    def test_missing(self):
        self.assertIsNone(parse_table("<p>更新待ち</p>",20,"2026-12-02"))
        self.assertIsNone(parse_table(table("12月3日","初日","11:57","18:32","長潮"),24,"2026-12-02"))
    def test_duplicate(self):
        s=table("12月3日","初日","11:57","18:32","長潮")
        self.assertIsNone(parse_table(s+s,24,"2026-12-03"))
if __name__=="__main__": unittest.main()
