import unittest
from collect_original_exhibition_preview_v2 import attach_original_preview
from build_original_exhibition_v2 import build_original_exhibition
DAY='2026-11-28'
def candidate(day=DAY,race=1,partial=False):
    return build_original_exhibition(day,13,race,[dict(boat=i,lap_time=None if partial else 36.8,turn_time=None if partial else 11.3) for i in range(1,7)],'https://www.boatrace-amagasaki.jp/','2026-11-28T12:00:00+09:00')
def race(venue=13,status='scheduled',number=1):
    return dict(venue=venue,status=status,race=number,exhibition={'preserve':True})
class Tests(unittest.TestCase):
    def attach(self,rows,collector):
        return attach_original_preview(dict(date=DAY,races=rows),collector)['races']
    def test_complete(self):
        r=self.attach([race()],lambda d,n:candidate(d,n))[0]
        self.assertEqual(r['original_exhibition_status'],'candidate_complete')
        self.assertFalse(r['original_exhibition_candidate']['reviewed'])
        self.assertEqual(r['exhibition'],{'preserve':True})
    def test_tokuyama(self):
        def collect(d,n,v):
            return build_original_exhibition(d,v,n,[dict(boat=i,lap_time=36.8,turn_time=11.3) for i in range(1,7)],'https://www.boatrace-tokuyama.jp/','2026-11-28T12:00:00+09:00')
        r=self.attach([race(18)],collect)[0]
        self.assertEqual(r['original_exhibition_status'],'candidate_complete')
        self.assertEqual(r['original_exhibition_candidate']['venue'],18)
    def test_partial(self):
        r=self.attach([race()],lambda d,n:candidate(d,n,True))[0]
        self.assertEqual(r['original_exhibition_status'],'candidate_partial')
        self.assertIsNone(r['original_exhibition_candidate']['rows'][0]['lap_time'])
    def test_exclusions(self):
        calls=[]
        rows=self.attach([race(17),race(status='cancelled'),race(status='finished')],lambda *a:calls.append(a))
        self.assertFalse(calls)
        self.assertTrue(all('original_exhibition_candidate' not in r for r in rows))
    def test_wrong_race(self):
        r=self.attach([race()],lambda d,n:candidate(d,2))[0]
        self.assertEqual(r['original_exhibition_status'],'unavailable')
        self.assertNotIn('original_exhibition_candidate',r)
    def test_wrong_date(self):
        r=self.attach([race()],lambda d,n:candidate('2026-11-27',n))[0]
        self.assertEqual(r['original_exhibition_status'],'unavailable')
    def test_wrong_venue(self):
        r=self.attach([race()],lambda d,n:dict(candidate(d,n),venue=17))[0]
        self.assertEqual(r['original_exhibition_status'],'unavailable')
    def test_reviewed_flag(self):
        r=self.attach([race()],lambda d,n:dict(candidate(d,n),reviewed=True))[0]
        self.assertEqual(r['original_exhibition_status'],'unavailable')
    def test_failure_isolated(self):
        def collect(d,n):
            if n==1:raise TimeoutError()
            return candidate(d,n)
        rows=self.attach([dict(race(),original_exhibition_candidate={'old':True}),race(number=2)],collect)
        self.assertNotIn('original_exhibition_candidate',rows[0])
        self.assertEqual(rows[0]['original_exhibition_status'],'unavailable')
        self.assertEqual(rows[1]['original_exhibition_status'],'candidate_complete')
if __name__=='__main__':unittest.main()
