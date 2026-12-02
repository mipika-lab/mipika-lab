import datetime as dt
import unittest
from build_analysis import build
class StartStats(unittest.TestCase):
    def test_actual_course_and_rank(self):
        day=dt.date(2026,12,2)
        entries=[dict(lane=i,course=7-i,registration=str(5000+i),finish=i,start_status="normal",st=.1 if i in (1,2) else .2,motor_number=i) for i in range(1,7)]
        p=dict(venue=1,race=1,entries=entries)
        r=dict(p,winning_method="差し")
        out=list(build([(day,p)],[(day-dt.timedelta(days=1),r)],day))[0]
        self.assertEqual(out["course_basis"],"actual_result_course")
        e=out["entries"][0]
        self.assertEqual(e["courses"]["6"]["average_rank"],1)
        self.assertEqual(e["courses"]["6"]["win_rate"],100)
        self.assertEqual(e["courses"]["1"]["starts"],0)
        self.assertEqual(out["entries"][2]["courses"]["4"]["average_rank"],3)
if __name__=="__main__": unittest.main()
