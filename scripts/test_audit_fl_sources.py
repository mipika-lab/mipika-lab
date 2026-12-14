import datetime as dt
import unittest
from urllib.parse import urlsplit
from audit_fl_sources import SITES,links,HEADING,compact,normalized_url,priority,document_date
class AuditTest(unittest.TestCase):
    def test_venues(self):
        self.assertEqual(set(SITES),set(range(1,25)))
        expected=["kiryu-kyotei.com","boatrace-toda.jp","boatrace-edogawa.com","heiwajima.gr.jp","boatrace-tamagawa.com","boatrace-hamanako.jp","gamagori-kyotei.com","boatrace-tokoname.jp","boatrace-tsu.com","boatrace-mikuni.jp","boatrace-biwako.jp","boatrace-suminoe.jp","boatrace-amagasaki.jp","n14.jp","marugameboat.jp","kojimaboat.jp","boatrace-miyajima.com","boatrace-tokuyama.jp","boatrace-shimonoseki.jp","wmb.jp","boatrace-ashiya.com","boatrace-fukuoka.com","boatrace-karatsu.jp","omurakyotei.jp"]
        self.assertEqual([urlsplit(SITES[i]).hostname.removeprefix("www.") for i in range(1,25)],expected)
        self.assertEqual(len(set(expected)),24)
    def test_links(self):
        html='<a href="/race.pdf">出走表PDF</a><a href="https://other.example/x.pdf">出走表</a>'
        self.assertEqual(len(links(html,"https://www.example.com/")),1)
        self.assertEqual(len(links('<a href="/a.pdf"><img alt="出走表"></a>',"https://www.example.com/")),1)
        self.assertTrue(HEADING.search(compact("Ｆ・Ｌ休み 未消化選手")))
    def test_document_identity(self):
        html='<a href="/calendar.pdf">年間カレンダー</a><a href="/bangumihyo/202612140301住之江.pdf?d=1">出走表</a><a href="/bangumihyo/202612140301住之江.pdf?d=2">出走表</a>'
        rows=links(html,"https://www.example.com/")
        self.assertEqual(len(rows),1)
        self.assertIn("%E4%BD%8F",rows[0]["url"])
        self.assertEqual(normalized_url(rows[0]["url"]),rows[0]["url"])
        self.assertEqual(document_date(rows[0]["url"]),dt.date(2026,12,14))
        today=dt.date(2026,12,14)
        newer=dict(url="https://www.example.com/20261214.pdf",format="pdf")
        older=dict(url="https://www.example.com/20261122.pdf",format="pdf")
        self.assertLess(priority(newer,today),priority(older,today))
if __name__=="__main__":unittest.main()
