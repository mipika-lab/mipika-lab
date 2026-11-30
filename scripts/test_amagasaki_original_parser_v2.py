import unittest
from extract_amagasaki_original_v2 import extract_candidates
def fixture(rows=None,day='20261130'):
    rows=rows if rows is not None else [(i,'36.80','11.30') for i in range(1,7)]
    return f'<div class="js-sub_tabs"><a data-kind="2" data-day="{day}" data-race="8">展示</a></div><table><tr><th>艇番</th><th>1周タイム</th><th>まわり足タイム</th></tr>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in r)+'</tr>' for r in rows)+'</table>'
def parse(html):
    return extract_candidates(html,'2026-11-30',8,'https://www.boatrace-amagasaki.jp/','2026-11-30T12:00:00+09:00')
class Tests(unittest.TestCase):
    def test_complete(self):
        d=parse(fixture());self.assertEqual(d['status'],'complete');self.assertEqual(len(d['rows']),6);self.assertFalse(d['reviewed'])
    def test_missing(self):
        self.assertEqual(parse(fixture([(1,'--','11.30')]))['status'],'partial')
    def test_identity(self):
        with self.assertRaises(ValueError):parse(fixture(day='20261129'))
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse(fixture([(1,'36.80','11.30')]*2))
    def test_bad_value(self):
        with self.assertRaises(ValueError):parse(fixture([(1,'unknown','11.30')]))
    def test_wrong_layout(self):
        with self.assertRaises(ValueError):parse(fixture().replace('艇番','順位'))
if __name__=='__main__':unittest.main()
