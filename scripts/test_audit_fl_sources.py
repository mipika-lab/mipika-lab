import unittest
from audit_fl_sources import SITES,links,HEADING,compact
class AuditTest(unittest.TestCase):
    def test_venues(self):
        self.assertEqual(set(SITES),set(range(1,25)))
        self.assertIn("karatsu",SITES[21])
        self.assertIn("omura",SITES[24])
        self.assertIn("boatrace-mikuni.jp",SITES[10])
        self.assertIn("omurakyotei.jp",SITES[24])
    def test_links(self):
        html='<a href="/race.pdf">出走表PDF</a><a href="https://other.example/x.pdf">出走表</a>'
        self.assertEqual(len(links(html,"https://www.example.com/")),1)
        self.assertEqual(len(links('<a href="/a.pdf"><img alt="出走表"></a>',"https://www.example.com/")),1)
        self.assertTrue(HEADING.search(compact("Ｆ・Ｌ休み 未消化選手")))
if __name__=="__main__":unittest.main()
