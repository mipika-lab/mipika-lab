import unittest
from analysis_cache_parity import compare

class ParityTest(unittest.TestCase):
    def test_all_venues_and_order(self):
        rows=[dict(date="2026-12-15",venue=v,race=1,entries=[{"score":3}]) for v in range(1,25)]
        self.assertTrue(compare(rows,list(reversed(rows)))["passed"])
        changed=[dict(x) for x in rows]
        changed[23]["entries"]=[{"score":4}]
        result=compare(changed,rows)
        self.assertFalse(result["passed"])
        self.assertEqual(result["differences"],[{"race":["2026-12-15",24,1],"fields":["entries"]}])
        self.assertFalse(compare(rows[:-1],rows)["passed"])
        with self.assertRaises(ValueError):compare(rows+rows[:1],rows)

if __name__=="__main__":unittest.main()
