import unittest
from extract_exhibition_v2 import extract_exhibition

DAY='2026-11-30'
def fixture():
    identity=dict(date=DAY,stadium_number=13,race_number=8)
    racers={str(i):dict(entry_number=i,course_number=i,exhibition_time=6.7+i/100,start_timing=.12,tilt_adjustment=-.5) for i in range(1,7)}
    preview={**identity,'racers':racers}
    program={**identity,'preview':preview}
    return {'programs':{'stadiums':{'13':{'races':{'8':program}}}}},program,preview,racers

class ExhibitionTests(unittest.TestCase):
    def test_complete(self):
        d,*_=fixture()
        result=extract_exhibition(d,DAY,13,8)
        self.assertEqual(result['status'],'complete')
        self.assertEqual([r['boat'] for r in result['rows']],list(range(1,7)))
        self.assertEqual(result['rows'][0]['tilt'],-.5)
    def test_negative_st(self):
        d,p,v,r=fixture();r['3'].update(start_timing=-.02,start_timing_source='F.02')
        row=extract_exhibition(d,DAY,13,8)['rows'][2]
        self.assertEqual(row['start_timing'],-.02)
        self.assertEqual(row['start_timing_source'],'F.02')
    def test_zero_st(self):
        d,p,v,r=fixture();r['1']['start_timing']=0
        self.assertEqual(extract_exhibition(d,DAY,13,8)['rows'][0]['start_timing'],0)
    def test_missing_preview(self):
        d,p,v,r=fixture();p.pop('preview')
        self.assertIsNone(extract_exhibition(d,DAY,13,8))
    def test_empty_preview(self):
        d,p,v,r=fixture();v['racers']={}
        self.assertIsNone(extract_exhibition(d,DAY,13,8))
    def test_partial(self):
        d,p,v,r=fixture();r.pop('6');r['1'].pop('exhibition_time')
        result=extract_exhibition(d,DAY,13,8)
        self.assertEqual(result['status'],'partial')
        self.assertIsNone(result['rows'][0]['exhibition_time'])
    def test_invalid_numeric(self):
        for value in [False,float('nan'),float('inf'),'6.70',0,-1]:
            with self.subTest(value=value):
                d,p,v,r=fixture();r['1']['exhibition_time']=value
                self.assertIsNone(extract_exhibition(d,DAY,13,8)['rows'][0]['exhibition_time'])
    def test_duplicate_course(self):
        d,p,v,r=fixture();r['1']['course_number']=2
        with self.assertRaises(ValueError): extract_exhibition(d,DAY,13,8)
    def test_changed_entry(self):
        d,p,v,r=fixture();r['1']['course_number']=3;r['3']['course_number']=1
        self.assertEqual(extract_exhibition(d,DAY,13,8)['rows'][0]['course'],3)
    def test_program_identity(self):
        d,p,v,r=fixture();p['race_number']=9
        with self.assertRaises(ValueError): extract_exhibition(d,DAY,13,8)
    def test_preview_identity(self):
        d,p,v,r=fixture();v['date']='2026-11-29'
        with self.assertRaises(ValueError): extract_exhibition(d,DAY,13,8)
    def test_boat_identity(self):
        d,p,v,r=fixture();r['1']['entry_number']=2
        with self.assertRaises(ValueError): extract_exhibition(d,DAY,13,8)
    def test_missing_optional_times(self):
        d,*_=fixture()
        self.assertTrue(all(row['lap_time'] is None and row['straight_time'] is None for row in extract_exhibition(d,DAY,13,8)['rows']))
    def test_no_result_substitution(self):
        d,p,v,r=fixture();p['result']=v;p.pop('preview')
        self.assertIsNone(extract_exhibition(d,DAY,13,8))

if __name__=='__main__': unittest.main()
