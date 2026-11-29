import unittest
from build_winner_course_analysis_v2 import aggregate

def row(race=1, **kw):
    return dict(dict(date='2026-10-24',venue=12,race=race,course=2,finish='2',status='matched',winner_course=1,winning_method_code=1),**kw)

class AggregateTests(unittest.TestCase):
    def test_cross_rates(self):
        d=aggregate({'races':[row(),row(2,winner_course=3,winning_method_code=3),row(3,winner_course=3,winning_method_code=3),row(4,winner_course=3,winning_method_code=4),row(5,winner_course=2,finish='1',winning_method_code=2),row(6,finish='F',status='matched_special')]})
        g=d['courses'][2]
        self.assertEqual((g['starts'],g['normal_starts'],g['wins'],g['losses'],g['special']),(6,5,1,4,1))
        self.assertEqual(g['loss_by_course_method']['3'],{'3':2,'4':1})
        self.assertEqual(g['loss_by_course_method_pct']['3'],{'3':40.0,'4':20.0})
        self.assertEqual(g['loss_by_course_method_pct']['1'],{'1':20.0})
        self.assertEqual(g['win_method_pct'],{'2':20.0})
        self.assertEqual(g['winner_share_pct']['3'],75.0)
        self.assertEqual(g['loss_method_pct'],{'1':20.0,'3':40.0,'4':20.0})
    def test_all_courses(self):
        d=aggregate({'races':[row(c,course=c,winner_course=c,finish='1') for c in range(1,7)]})
        self.assertEqual(d['total'],6)
        for g in d['courses'].values():
            self.assertEqual(g['win_method_pct'],{'1':100.0})
            self.assertEqual(g['losses'],0)
    def test_empty(self):
        d=aggregate({'races':[]})
        self.assertEqual(len(d['courses']),6)
        self.assertTrue(all(g['normal_starts']==0 and g['winner_share_pct']['1'] is None for g in d['courses'].values()))
    def test_special_only(self):
        g=aggregate({'races':[row(finish='落水',status='matched_special')]})['courses'][2]
        self.assertEqual(g['special'],1)
        self.assertEqual(g['normal_starts'],0)
        self.assertEqual(g['loss_method_pct'],{})
    def test_duplicate(self):
        with self.assertRaises(ValueError): aggregate({'races':[row(),row()]})
    def test_unresolved(self):
        with self.assertRaises(ValueError): aggregate({'races':[], 'unresolved_targets':[{}]})
    def test_invalid(self):
        for patch in [dict(course=7),dict(status='review'),dict(winner_course=2),dict(winner_course=0),dict(winning_method_code=None),dict(finish='1'),dict(status='matched_special',finish='2')]:
            with self.subTest(patch=patch),self.assertRaises(ValueError): aggregate({'races':[row(**patch)]})

if __name__=='__main__':
    unittest.main()
