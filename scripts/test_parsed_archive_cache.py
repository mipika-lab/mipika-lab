import datetime as dt
import tempfile
import unittest
from pathlib import Path
from parsed_archive_cache import parse_cached

class ParsedCacheTest(unittest.TestCase):
    def test_reuse_and_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/"archive"
            source.write_bytes(b"original")
            day=dt.date(2026,1,1)
            calls=[]
            def unpack(path,day):
                calls.append(path.read_bytes())
                return path.read_bytes()
            def parse(raw,date,rejected):
                if rejected is not None:
                    rejected.append({"reason":"fixture"})
                return {(1,1):{"date":date,"raw":raw.decode()}}
            def run(version="v1",quarantine=True):
                return parse_cached(source,day,quarantine,root/"cache",version,parse,unpack)
            cold=run()
            warm=run()
            self.assertEqual(cold[:2],warm[:2])
            self.assertFalse(cold[2])
            self.assertTrue(warm[2])
            self.assertEqual(len(calls),1)
            source.write_bytes(b"corrected")
            self.assertFalse(run()[2])
            self.assertFalse(run("v2")[2])
            self.assertFalse(run("v2",False)[2])
            (root/"cache"/"20260101.json.gz").write_bytes(b"broken")
            self.assertFalse(run("v2",False)[2])

if __name__=="__main__":
    unittest.main()
