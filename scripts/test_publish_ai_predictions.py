import json
import tempfile
import unittest
from pathlib import Path
from publish_ai_predictions import build

class PublishPredictionTests(unittest.TestCase):
    def test_verified_prediction_and_result(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root);p=base/"pred"/"20261204";r=base/"results"/"20261204"
            p.mkdir(parents=True);r.mkdir(parents=True)
            picks=dict(date="2026-12-04",venue=1,race=1,status="pre_deadline_prediction",
                observed_at="2026-12-04T12:00:00+09:00",deadline="2026-12-04T13:00:00+09:00",
                main=["1-2-3","1-2-4","1-3-2","1-3-4","1-4-2","1-4-3"],
                upset=["2-1-3","2-1-4","2-3-1","2-3-4"])
            (p/"01-01.json").write_text(json.dumps(picks))
            (r/"01-01.json").write_text(json.dumps(dict(date="2026-12-04",venue=1,race=1,trifecta=dict(combination="1-2-3",payout=1230))))
            items=build(base/"pred",base/"results","2026-12-04")["predictions"]
            self.assertEqual(len(items),1)
            self.assertTrue(items[0]["judgment"]["hit"])
            picks["observed_at"]="2026-12-04T13:01:00+09:00"
            (p/"01-01.json").write_text(json.dumps(picks))
            self.assertEqual(build(base/"pred",base/"results","2026-12-04")["predictions"],[])

if __name__=="__main__":
    unittest.main()
