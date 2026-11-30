import unittest,copy
from merge_reviewed_races_v2 import merge
def fixture():
    a=dict(date='2026-11-16',venue=13,race=10,finish='2',course=3,status='matched',source_racer=5264,winner_course=1,winning_method_code=1)
    url='https://www.boatrace.jp/owpc/pc/race/raceresult?hd=20261116&jcd=13&rno=10'
    old=dict(a,date='2026-10-24')
    e=dict(a,archive_finish='2',archive_course=3,official_url=url,official_tables=[[['fixture']]])
    d=dict(a,official_url=url,approved=True,reviewer_confirmed=True)
    return dict(races=[old]),dict(races=[a]),dict(races=[e]),[d]
class Tests(unittest.TestCase):
    def test_merge(self):
        x=fixture();before=copy.deepcopy(x)
        merged,stats=merge(*x)
        self.assertEqual(stats['total'],2)
        self.assertEqual(stats['courses'][3]['losses'],2)
        self.assertEqual(x,before)
        self.assertTrue(merged['races'][1]['official_reviewed'])
    def test_unapproved_omitted(self):
        x=fixture()
        self.assertEqual(merge(*x[:3],[])[1]['total'],1)
    def test_rejections(self):
        for k,v in [('approved',False),('reviewer_confirmed',False),('course',4),('finish','1'),('winner_course',2),('winning_method_code',3),('official_url','https://example.com')]:
            with self.subTest(k=k):
                x=fixture();x[3][0][k]=v
                with self.assertRaises(ValueError):merge(*x)
    def test_duplicate(self):
        x=fixture();x[3].append(dict(x[3][0]))
        with self.assertRaises(ValueError):merge(*x)
    def test_existing(self):
        x=fixture();x[0]['races'].append(dict(x[1]['races'][0]))
        with self.assertRaises(ValueError):merge(*x)
    def test_missing_evidence(self):
        x=fixture();x[2]['races'].clear()
        with self.assertRaises(ValueError):merge(*x)
if __name__=='__main__':unittest.main()
