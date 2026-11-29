import unittest
from collect_live_schedule_v2 import entries_from_program
from build_live_schedule_v2 import build_live_schedule

DAY='2026-11-30'
def race(n=1,**kw):
    return dict(dict(date=DAY,stadium_number=13,race_number=n,racers={'1':{'number':5264,'entry_number':1},**{str(i):{'number':4000+i,'entry_number':i} for i in range(2,7)}},closed_at=DAY+' 12:05:00'),**kw)
def doc(*races):
    return {'programs':{'stadiums':{'13':{'races':{str(i):r for i,r in enumerate(races,1)}}}}}

class ProgramTests(unittest.TestCase):
    def test_target(self):
        rows=entries_from_program(doc(race()),DAY)
        self.assertEqual(rows,[dict(racer_id=5264,date=DAY,venue=13,race=1,boat=1,status='scheduled',deadline='12:05')])
        snapshot=build_live_schedule(DAY,rows,DAY+'T10:00:00+09:00')
        self.assertEqual(len(snapshot['races']),1)
    def test_multiple(self):
        self.assertEqual(len(entries_from_program(doc(race(),race(2)),DAY)),2)
    def test_no_target(self):
        r=race()
        r['racers']['1']['number']=4001
        self.assertEqual(entries_from_program(doc(r),DAY),[])
    def test_cancelled(self):
        self.assertEqual(entries_from_program(doc(race(day_number_source='中止')),DAY)[0]['status'],'cancelled')
    def test_finished(self):
        result=dict(date=DAY,stadium_number=13,race_number=1,racers={'1':{'place_number':1}})
        self.assertEqual(entries_from_program(doc(race(result=result)),DAY)[0]['status'],'finished')
    def test_wrong_result(self):
        result=dict(date='2026-11-29',stadium_number=13,race_number=1,racers={'1':{'place_number':1}})
        with self.assertRaises(ValueError): entries_from_program(doc(race(result=result)),DAY)
    def test_missing_deadline(self):
        self.assertIsNone(entries_from_program(doc(race(closed_at=None)),DAY)[0]['deadline'])
    def test_bad_deadline(self):
        with self.assertRaises(ValueError): entries_from_program(doc(race(closed_at='2026-11-29 12:05:00')),DAY)
    def test_wrong_race(self):
        with self.assertRaises(ValueError): entries_from_program(doc(race(2)),DAY)
    def test_empty_stadiums(self):
        with self.assertRaises(ValueError): entries_from_program({'programs':{'stadiums':{}}},DAY)
    def test_missing_racers(self):
        with self.assertRaises(ValueError): entries_from_program(doc(race(racers={})),DAY)
    def test_duplicate_target(self):
        r=race()
        r['racers']['2']['number']=5264
        with self.assertRaises(ValueError): entries_from_program(doc(r),DAY)

if __name__=='__main__':
    unittest.main()
