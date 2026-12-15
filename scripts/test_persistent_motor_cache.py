import datetime as dt
import tempfile
import unittest
from pathlib import Path
from racer_summary_cache import SummaryCache

class MotorCacheTest(unittest.TestCase):
    def test_dependency_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"motors.json"
            day=dt.date(2026,12,15)
            since=dt.date(2026,1,1)
            rows=[dict(registration="1234",course=1,finish=1,_exhibition_rank=2)]
            prior={("1234",1):[dict(_date="2025-12-20",_venue=2,motor_number=3,finish=2)]}
            c=SummaryCache(path,"v1")
            self.assertEqual(c.get_motor(rows,since,day,prior,lambda:{"score":1}),{"score":1})
            c.save()
            c=SummaryCache(path,"v1")
            self.assertEqual(c.get_motor(rows,since,day,prior,lambda:self.fail("expected cache hit")),{"score":1})
            changed={("1234",1):[dict(prior[("1234",1)][0],finish=3)]}
            self.assertEqual(c.get_motor(rows,since,day,changed,lambda:{"score":2}),{"score":2})
            self.assertEqual(c.get_motor([dict(rows[0],_exhibition_rank=3)],since,day,prior,lambda:{"score":3}),{"score":3})
            self.assertEqual(c.get_motor(rows,since,day+dt.timedelta(days=1),prior,lambda:{"score":4}),{"score":4})
            self.assertEqual(c.get_motor(rows,since+dt.timedelta(days=1),day,prior,lambda:{"score":5}),{"score":5})

if __name__=="__main__":
    unittest.main()
