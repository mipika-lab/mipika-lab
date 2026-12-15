import hashlib
import tempfile
import unittest
from pathlib import Path
from build_incremental_analysis import build
from preview_analysis_dedup import encode

class IncrementalTest(unittest.TestCase):
    def test_cold_warm_changed_deleted_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            source=base/"source"
            cache=base/"cache"
            index={}
            def write(r,n):
                rel=f"20261215/13-{r:02}.json"
                p=source/rel
                p.parent.mkdir(parents=True,exist_ok=True)
                raw=encode({"schema_version":1,"date":"2026-12-15","venue":13,"race":r,"entries":[{"lane":1,"stats":{"n":n}}]})
                p.write_bytes(raw)
                index[rel]=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
                return p
            first=write(1,1)
            second=write(2,1)
            def run(n):
                root=base/str(n)/"site-preview"
                (root/"preview").mkdir(parents=True)
                (root/"analysis-loader.js").write_text('new URLSearchParams(root.location.search).get("analysis_preview")==="1";const compressedChunks=false;')
                for folder in (root,root/"preview"):
                    for name in ("race-detail.html","motor-detail.html"):
                        (folder/name).write_text("MipikaAnalysis.read; analysis-loader.js?v=2")
                return build(source,root,cache,index),root
            a,root=run(1)
            self.assertEqual((a["reused"],a["rebuilt"]),(0,2))
            raw=first.read_bytes()
            first.unlink()
            a,warm=run(2)
            self.assertEqual((a["reused"],a["rebuilt"]),(2,0))
            for p in (root/"data/analysis-selective").rglob("*"):
                if p.is_file():self.assertEqual(p.read_bytes(),(warm/p.relative_to(root)).read_bytes())
            first.write_bytes(raw)
            write(2,2)
            a,_=run(3)
            self.assertEqual((a["reused"],a["rebuilt"]),(1,1))
            del index["20261215/13-02.json"]
            a,out=run(4)
            self.assertEqual((a["reused"],a["rebuilt"]),(1,0))
            self.assertFalse((out/"data/analysis-selective/20261215/13-02.json").exists())
            for p in (cache/"chunks").glob("*.gz"):p.write_bytes(b"corrupt")
            a,_=run(5)
            self.assertEqual((a["reused"],a["rebuilt"]),(0,1))

if __name__=="__main__":unittest.main()
