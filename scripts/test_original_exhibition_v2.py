import unittest
from build_original_exhibition_v2 import build_original_exhibition
class OriginalTests(unittest.TestCase):
    def build(self,rows,venue=13):
        return build_original_exhibition('2026-11-30',venue,8,rows,'https://example.invalid/source','2026-11-30T12:00:00+09:00')
    def test_complete(self):
        d=self.build([dict(boat=i,lap_time=36.8,turn_time=11.3) for i in range(1,7)])
        self.assertEqual(d['status'],'complete')
        self.assertEqual(d['metrics'],['lap_time','turn_time'])
        self.assertFalse(d['reviewed'])
    def test_partial(self):
        self.assertEqual(self.build([dict(boat=1,lap_time=36.8)])['status'],'partial')
    def test_unsupported(self):
        with self.assertRaises(ValueError):self.build([],11)
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.build([dict(boat=1),dict(boat=1)])
    def test_invalid(self):
        for v in [False,0,-1,float('nan'),'36.8']:
            with self.subTest(v=v):
                with self.assertRaises(ValueError):self.build([dict(boat=1,lap_time=v)])
    def test_no_straight(self):
        self.assertNotIn('straight_time',self.build([dict(boat=1,straight_time=6.8)])['rows'][0])
if __name__=='__main__':unittest.main()
