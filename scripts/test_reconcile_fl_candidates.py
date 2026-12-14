import unittest
from reconcile_fl_candidates import reconcile, merge_repair
class TestReconcile(unittest.TestCase):
    def test_unique_is_not_verified(self):
        p=[dict(source_url="official",basis="dated_card",observed_at="2026-12-14T15:00:00+09:00",rows=[dict(registration="4710",days=30)])]
        key="2026-11-03/15/05/4710/F"
        h=dict(registrations=["4710"],coverage=[dict(date="2026-11-03",status="parsed")],incidents={key:dict(id=key,registration="4710",date="2026-11-03",venue=15,race=5,kind="F",source_url="https://www.boatrace.jp/owpc/pc/race/raceresult?hd=20261103&jcd=15&rno=5")})
        row=reconcile(p,[h])["rows"][0]
        self.assertEqual(row["status"],"single_candidate")
        self.assertFalse(row["official_link_verified"])
        self.assertEqual(row["pending"],{"F":None,"L":None})
        self.assertEqual(reconcile(p,[dict(h,incidents={})])["rows"][0]["status"],"no_candidate")
        with self.assertRaises(ValueError):reconcile(p,[h,h])
    def test_merge_repair(self):
        old=dict(date="2026-10-14",status="partial",races=155,rejected=1,sha256="abc",archive_url="official")
        fixed=dict(old,status="parsed",races=156,rejected=0)
        h=dict(registrations=["4710"],coverage=[old],incidents={})
        r=dict(h,coverage=[fixed])
        merged=merge_repair([h],r)
        self.assertEqual(merged["coverage"],[fixed])
        self.assertFalse(merged["complete"])
        self.assertFalse(merged["period_links_verified"])
        for bad in (dict(fixed,sha256="different"),dict(fixed,races=155),dict(fixed,rejected=1),dict(fixed,date="2026-10-15")):
            with self.assertRaises(ValueError):merge_repair([h],dict(r,coverage=[bad]))
        with self.assertRaises(ValueError):merge_repair([h],dict(r,coverage=[]))
if __name__=="__main__":unittest.main()
