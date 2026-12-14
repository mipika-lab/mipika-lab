import unittest
from build_fl_unserved_flags import build
class FlagsTest(unittest.TestCase):
    def test_positive_only(self):
        day="2026-12-14"
        r=dict(source_url="https://www.boatrace-fukuoka.com/a.pdf",observed_at=day+"T12:00:00+09:00",date=day,status="collected",rows=[dict(registration="4710",days=30)])
        self.assertTrue(build([(22,r)],day)["entries"]["4710"]["verified"])
        self.assertFalse(build([(22,r)],"2026-12-15")["entries"])
        self.assertFalse(build([(9,r)],day)["entries"])
        self.assertFalse(build([(22,dict(r,status="unverified"))],day)["entries"])
        k=dict(source_url="https://www.boatrace-karatsu.jp/a",observed_at=day+"T12:00:00+09:00",basis="pre_inspection_snapshot_current_meeting",rows=[dict(registration="4710",days=30,start="2026-12-15",end="2027-01-13")])
        self.assertTrue(build([(23,k)],day)["entries"]["4710"]["verified"])
        self.assertFalse(build([(22,r),(23,k)],day)["entries"])
if __name__=="__main__":unittest.main()
