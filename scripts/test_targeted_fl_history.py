import unittest
from collect_targeted_fl_history import candidates
class TestHistory(unittest.TestCase):
    def test_only_positive_verified_types(self):
        e=[dict(lane=i,registration=str(5000+i),start_status="normal",finish_status="01") for i in range(1,7)]
        e[0].update(start_status="F",finish_status="F")
        e[1].update(start_status="L",finish_status="L0")
        e[2].update(start_status="L",finish_status="L1")
        e[3].update(start_status="F",finish_status="01")
        r=dict(date="2026-11-01",venue=9,race=1,entries=e)
        rows=candidates({(9,1):r},{"5001","5002","5003","5004"})
        self.assertEqual({x["kind"] for x in rows.values()},{"F","L"})
        self.assertEqual(len(rows),2)
        self.assertTrue(all(x["rest_status"]=="unknown" for x in rows.values()))
        self.assertEqual(candidates({(9,1):r},{"9999"}),{})
        self.assertEqual(candidates({(9,1):dict(r,entries=e[:5])},{"5001"}),{})
if __name__=="__main__":unittest.main()
