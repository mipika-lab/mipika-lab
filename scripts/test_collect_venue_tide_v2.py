import unittest
from collect_venue_tide_v2 import attach_tides
DAY='2026-11-30'
META=[dict(venue=17,tidal_influence=True,reviewed=True,station='Q8',station_name='広島',evidence_url='https://example.invalid'),dict(venue=13,tidal_influence=None,reviewed=False,station=None)]
def prediction():
    return dict(date=DAY,station='Q8',kind='prediction',datum='fixture',samples=[dict(at=f'{DAY}T{i:02d}:00:00+09:00',height_cm=i*10) for i in range(24)],extrema=[])
def race(venue=17,deadline='12:30',status='scheduled'):
    return dict(venue=venue,deadline=deadline,status=status)
class Tests(unittest.TestCase):
    def run_attach(self,rows,loader=lambda *a:prediction(),meta=META):
        return attach_tides(dict(date=DAY,races=rows),loader,meta)['races']
    def test_reference(self):
        t=self.run_attach([race()])[0]['tide_context']
        self.assertEqual(t['reference_height_cm'],125)
        self.assertEqual(t['trend'],'rising')
        self.assertTrue(t['reference_only'])
        self.assertIsNone(t['actual_race_water_level'])
    def test_cache(self):
        calls=[]
        def loader(*a):calls.append(a);return prediction()
        rows=self.run_attach([race(),race(deadline='13:30')],loader)
        self.assertEqual(calls,[(DAY,'Q8')])
        self.assertEqual([r['tide_context']['reference_height_cm'] for r in rows],[125,135])
    def test_unknown_venue(self):
        self.assertNotIn('tide_context',self.run_attach([race(13)],lambda *a:self.fail('Unexpected fetch'))[0])
    def test_cancelled(self):
        self.assertNotIn('tide_context',self.run_attach([race(status='cancelled')],lambda *a:self.fail('Unexpected fetch'))[0])
    def test_no_deadline(self):
        self.assertNotIn('tide_context',self.run_attach([race(deadline=None)],lambda *a:self.fail('Unexpected fetch'))[0])
    def test_wrong_station(self):
        self.assertNotIn('tide_context',self.run_attach([race()],lambda *a:dict(prediction(),station='TK'))[0])
    def test_wrong_day(self):
        self.assertNotIn('tide_context',self.run_attach([race()],lambda *a:dict(prediction(),date='2026-11-29'))[0])
    def test_failure_and_stale_removal(self):
        calls=[]
        def fail(*a):calls.append(a);raise TimeoutError()
        rows=self.run_attach([dict(race(),tide_context={'stale':True}),race()],fail)
        self.assertEqual(len(calls),1)
        self.assertTrue(all('tide_context' not in r for r in rows))
    def test_no_interpolation_after_last_hour(self):
        t=self.run_attach([race(deadline='23:30')])[0]['tide_context']
        self.assertIsNone(t['reference_height_cm'])
        self.assertIsNone(t['trend'])
if __name__=='__main__':unittest.main()
