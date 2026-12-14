import unittest
from preview_analysis_dedup import pack,restore,encode,load

class BundleTest(unittest.TestCase):
    def test_round_trip(self):
        doc={"schema_version":1,"entries":[{"registration":"5000","motor_history":{"usage_history":[{"date":"2026-01-01","st":0.12}],"status":"verified"},"courses":{"1":[1,2]}},{"registration":"5001","motor_history":{"usage_history":[{"date":"2026-01-01","st":0.12}],"status":"verified"},"courses":{"1":[1,2]}}]}
        pool,rows={},{}
        packed=pack(doc,pool,rows)
        self.assertEqual(len(pool),2)
        self.assertEqual(len(rows),1)
        self.assertEqual(restore(load(encode(packed)),pool,rows),doc)
    def test_distinct_history(self):
        doc={"entries":[{"motor_history":{"usage_history":[{"st":0.1}]}},{"motor_history":{"usage_history":[{"st":0.2}]}}]}
        pool,rows={},{}
        self.assertEqual(restore(pack(doc,pool,rows),pool,rows),doc)
        self.assertEqual(len(rows),2)

if __name__=="__main__":unittest.main()
