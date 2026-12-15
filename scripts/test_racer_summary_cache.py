import tempfile
import unittest
from pathlib import Path
from build_analysis import summarize
from racer_summary_cache import SummaryCache

class CacheTest(unittest.TestCase):
    def test_reuse_correction_expiry_corruption_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"cache.json"
            row=dict(finish=1,st=.15,start_status="normal",_st_rank=1,_winner_method="逃げ",_winner_course=1,course=1,_other_finishes=((1,1),(2,2)),_date="2026-01-01",_venue=1,_race=1)
            rows=[row]
            c=SummaryCache(path,"v1")
            self.assertEqual(c.get(rows,True,summarize),summarize(rows,True))
            self.assertEqual(c.misses,1)
            c.save()
            c=SummaryCache(path,"v1")
            self.assertEqual(c.get(rows,True,summarize),summarize(rows,True))
            self.assertEqual(c.hits,1)
            for changed,other in [([dict(row,finish=2)],True),([],True),(rows,False),([dict(row,_other_finishes=((1,1),(2,3)))],True)]:
                self.assertEqual(c.get(changed,other,summarize),summarize(changed,other))
            self.assertEqual(c.misses,4)
            self.assertEqual(SummaryCache(path,"v2").old,{})
            path.write_text('{"version":"v1","entries":{},"checksum":"wrong"}')
            self.assertEqual(SummaryCache(path,"v1").old,{})
            path.write_text("broken")
            self.assertEqual(SummaryCache(path,"v1").old,{})

if __name__=="__main__":
    unittest.main()
