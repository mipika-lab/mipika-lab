import datetime as dt
import unittest
from select_motor_cycles import select

class SelectionTests(unittest.TestCase):
    def test_dates(self):
        base=dt.date(2026,12,2)
        data={"11":"2026-04-08","16":"2026-12-10"}
        for offset in (0,1,7):
            self.assertEqual(select(base+dt.timedelta(days=offset),data,base),{"11":"2026-04-08"})
        for offset in (-1,8,365):
            self.assertEqual(select(base+dt.timedelta(days=offset),data,base),{})
if __name__=="__main__":
    unittest.main()
