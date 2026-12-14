import unittest
from reconcile_fl_candidates import reconcile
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
if __name__=="__main__":unittest.main()
