import unittest
from selective_analysis_preview import pack,restore
from preview_analysis_dedup import load
class SelectiveTest(unittest.TestCase):
    def test_reuse_and_distinct_values(self):
        doc={"schema_version":1,"entries":[{"lane":1,"registration":"5000","courses":{"1":5},"motor_history":{"usage_history":[{"st":0.12}]}},{"lane":2,"registration":"5001","courses":{"1":5},"motor_history":{"usage_history":[{"st":0.13}]}}]}
        store={}
        packed=pack(doc,store)
        self.assertEqual(len(store),3)
        self.assertEqual(restore(packed,lambda key:load(store[key])),doc)
    def test_empty_and_null(self):
        doc={"entries":[{"motor_history":None,"courses":{}},{"motor_history":{},"courses":[]}]}
        store={}
        self.assertEqual(restore(pack(doc,store),lambda key:load(store[key])),doc)
if __name__=="__main__":unittest.main()
