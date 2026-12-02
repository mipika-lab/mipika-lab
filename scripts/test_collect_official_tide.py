import unittest
from collect_official_tide import attach_official
from parse_official_tide import parse_table
DAY="2026-12-02"
def row(v=19,t="17:00",status="scheduled"): return dict(venue=v,deadline=t,status=status)
def loader(day,v):
    return parse_table("<tr><td>2026/12/02</td><td>22:20</td><td>1.30m</td><td>15:44</td><td>2.96m</td></tr>",v,day)
class Test(unittest.TestCase):
    def test_attach(self):
        calls=[]
        def load(*a): calls.append(a); return loader(*a)
        rows=[row(),row(t="13:00"),row(status="cancelled"),row(17)]
        attach_official(dict(date=DAY,races=rows),load)
        self.assertEqual(calls,[(DAY,19)])
        self.assertEqual(rows[0]["official_tide"]["trend"],"falling")
        self.assertIsNone(rows[1]["official_tide"]["trend"])
        self.assertNotIn("official_tide",rows[2])
        self.assertNotIn("official_tide",rows[3])
    def test_failure(self):
        def fail(*a): raise TimeoutError()
        rows=[dict(row(),official_tide={"stale":True})]
        attach_official(dict(date=DAY,races=rows),fail)
        self.assertNotIn("official_tide",rows[0])
if __name__=="__main__":unittest.main()
