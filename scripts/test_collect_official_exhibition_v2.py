import unittest
from copy import deepcopy
from collect_official_exhibition_v2 import attach

DAY='2026-11-30'
def observation():
    return dict(date=DAY,venue=13,race=8,status='complete',source='boatrace.jp',collected_at=DAY+'T12:00:00+09:00',rows=[dict(boat=i,course=i,exhibition_time=6.8,start_timing=.12,tilt=-.5) for i in range(1,7)])
def snapshot():
    return dict(date=DAY,races=[dict(venue=13,race=8,status='scheduled',exhibition=observation())])
class OfficialTests(unittest.TestCase):
    def test_match(self):
        s=snapshot()
        old=deepcopy(s['races'][0]['exhibition'])
        attach(s,lambda *a:observation())
        r=s['races'][0]
        self.assertEqual(r['official_exhibition_status'],'observed')
        self.assertEqual(r['official_exhibition_differences'],[])
        self.assertEqual(r['exhibition'],old)
    def test_difference(self):
        s=snapshot(); d=observation();d['rows'][2]['start_timing']=-.02
        attach(s,lambda *a:d)
        r=s['races'][0]
        self.assertEqual(r['official_exhibition_differences'],[dict(boat=3,field='start_timing',official=-.02,archive=.12)])
        self.assertEqual(r['exhibition']['rows'][2]['start_timing'],.12)
    def test_unavailable(self):
        s=snapshot();old=deepcopy(s['races'][0]['exhibition'])
        def fail(*a): raise TimeoutError()
        attach(s,fail)
        self.assertEqual(s['races'][0]['official_exhibition_status'],'unavailable')
        self.assertEqual(s['races'][0]['exhibition'],old)
        self.assertNotIn('official_exhibition',s['races'][0])
    def test_wrong_identity(self):
        for k,v in [('date','2026-11-29'),('venue',12),('race',9)]:
            with self.subTest(field=k):
                s=snapshot();d=observation();d[k]=v
                attach(s,lambda *a:d)
                self.assertEqual(s['races'][0]['official_exhibition_status'],'unavailable')
                self.assertNotIn('official_exhibition',s['races'][0])
    def test_skip(self):
        for status in ('cancelled','finished'):
            s=snapshot();s['races'][0]['status']=status
            calls=[]
            attach(s,lambda *a:calls.append(a))
            self.assertEqual(calls,[])
    def test_no_archive(self):
        s=snapshot();s['races'][0].pop('exhibition')
        attach(s,lambda *a:observation())
        self.assertEqual(s['races'][0]['official_exhibition_status'],'observed')
        self.assertNotIn('exhibition',s['races'][0])
    def test_partial_archive(self):
        s=snapshot();s['races'][0]['exhibition']['status']='partial'
        attach(s,lambda *a:observation())
        self.assertNotIn('official_exhibition_differences',s['races'][0])
        self.assertEqual(s['races'][0]['official_exhibition_status'],'observed')

if __name__=='__main__':unittest.main()
