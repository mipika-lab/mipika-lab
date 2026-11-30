import unittest
from build_live_schedule_v2 import build_live_schedule

DAY='2026-11-30'
STAMP=DAY+'T12:00:00+09:00'
def entry(**kw):
    return dict(dict(racer_id=5264,date=DAY,venue=13,race=8,boat=3,status='scheduled',deadline='12:05'),**kw)

class LiveScheduleTests(unittest.TestCase):
    def build(self,*rows):
        return build_live_schedule(DAY,rows,STAMP)
    def test_filter(self):
        result=self.build(entry(),entry(racer_id=1234),entry(date='2026-11-29'))
        self.assertEqual(len(result['races']),1)
        self.assertEqual(result['racer_id'],5264)
    def test_all_venues(self):
        for v in range(1,25):
            with self.subTest(venue=v):
                r=self.build(entry(venue=v))['races'][0]
                self.assertIn(f'jcd={v:02d}',r['official_url'])
                self.assertIsNone(r['video_url'])
    def test_multiple_and_sort(self):
        rows=self.build(entry(race=9,deadline=None),entry(race=2,deadline='10:00'),entry())['races']
        self.assertEqual([r['race'] for r in rows],[2,8,9])
    def test_status(self):
        rows=self.build(entry(status='cancelled'),entry(race=9,status='finished'))['races']
        self.assertEqual([r['status'] for r in rows],['cancelled','finished'])
    def test_empty(self):
        self.assertEqual(self.build()['races'],[])
    def test_invalid_identity(self):
        for patch in [dict(venue=0),dict(venue=25),dict(race=13),dict(boat=7),dict(boat=True)]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                self.build(entry(**patch))
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.build(entry(),entry())
    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            self.build(entry(status='unknown'))
    def test_invalid_deadline(self):
        for t in ['25:00','12:00:01','12:00+09:00']:
            with self.subTest(t=t),self.assertRaises(ValueError):
                self.build(entry(deadline=t))
    def test_timestamp(self):
        for stamp in [DAY+'T12:00:00','2026-11-29T12:00:00+09:00']:
            with self.assertRaises(ValueError):
                build_live_schedule(DAY,[entry()],stamp)

if __name__=='__main__':
    unittest.main()
