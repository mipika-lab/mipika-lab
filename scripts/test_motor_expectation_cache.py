import unittest
from build_analysis import course_adjusted_performance

class MotorExpectationTest(unittest.TestCase):
    def test_reuse_preserves_residuals(self):
        prior={("1234",1):[dict(_date="2026-01-01",_venue=2,motor_number=3,finish=2) for _ in range(10)]}
        row=dict(registration="1234",course=1,finish=1,_date="2026-02-01",_venue=1,motor_number=4)
        rows=[row,dict(row,finish=3)]
        cache={}
        self.assertEqual(course_adjusted_performance(rows,prior,cache),course_adjusted_performance(rows,prior))
        self.assertEqual(len(cache),1)
        self.assertEqual(course_adjusted_performance([dict(row,_venue=2,motor_number=3)],prior,cache)["samples"],0)
        self.assertEqual(len(cache),2)

if __name__=="__main__":
    unittest.main()
