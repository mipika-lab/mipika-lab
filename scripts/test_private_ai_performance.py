import json
import tempfile
import unittest
from pathlib import Path
from datetime import date
from private_ai_performance import summarize

class PrivatePerformanceTests(unittest.TestCase):
    def test_main_and_upset_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"predictions"/"20261204";r=root/"results"/"20261204"
            p.mkdir(parents=True);r.mkdir(parents=True)
            main=["1-2-3","1-2-4","1-3-2","1-3-4","1-4-2","1-4-3"]
            upset=["2-1-3","2-1-4","2-3-1","2-3-4"]
            for n,combo in [(1,"1-2-3"),(2,"2-1-3"),(3,"3-1-2")]:
                d=dict(date="2026-12-04",venue=1,race=n,status="pre_deadline_prediction",
                       observed_at="2026-12-04T12:00:00+09:00",deadline="2026-12-04T13:00:00+09:00",
                       main=main,upset=upset)
                (p/f"01-{n:02}.json").write_text(json.dumps(d))
                (r/f"01-{n:02}.json").write_text(json.dumps(dict(date="2026-12-04",venue=1,race=n,trifecta=dict(combination=combo,payout=1000))))
            result=summarize(root/"predictions",root/"results",date(2026,12,4))
            self.assertEqual(result["all"]["races"],3)
            self.assertEqual(result["all"]["main_pct"],33.33)
            self.assertEqual(result["all"]["upset_pct"],33.33)
            self.assertEqual(result["all"]["total_pct"],66.67)
            self.assertEqual(result["venue_01"]["races"],3)

if __name__=="__main__":
    unittest.main()
