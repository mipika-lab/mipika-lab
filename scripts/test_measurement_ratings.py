import unittest
from build_original_exhibition_v2 import measurement_ratings
class Tests(unittest.TestCase):
    def test_ranks(self):
        rows=[dict(boat=i,turn_time=11+i/10,lap_time=36.0) for i in range(1,7)]
        a=measurement_ratings({"rows":rows})
        self.assertEqual(a[1]["turn_time"]["rating"],5)
        self.assertEqual(a[6]["turn_time"]["rating"],1)
        self.assertEqual(a[1]["lap_time"]["rank"],3.5)
        self.assertNotIn("straight_time",a[1])
        rows[1]["turn_time"]=None
        self.assertNotIn("turn_time",measurement_ratings({"rows":rows})[1])
        self.assertEqual(measurement_ratings({"rows":rows[:5]}),{})
if __name__=="__main__":
    unittest.main()
