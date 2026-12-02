import unittest,tempfile,json
from pathlib import Path
from build_result_coverage import build
class Coverage(unittest.TestCase):
    def test_all_venues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); p=root/"20261201";p.mkdir()
            for v in range(1,25):
                for r in range(1,13):
                    (p/f"{v:02}-{r:02}.json").write_text(json.dumps(dict(date="2026-12-01",venue=v,race=r)))
            (p/"01-01.json").write_text(json.dumps(dict(date="2026-11-30",venue=1,race=1)))
            d=build(root,"2026-12-01")
            self.assertEqual(d["races"],287)
            self.assertEqual(len(d["venues"]),24)
            self.assertNotIn(1,d["venues"]["1"])
if __name__=="__main__":unittest.main()
