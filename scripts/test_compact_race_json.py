import datetime as dt
import tempfile
import unittest
from pathlib import Path
from compact_race_json import compact, run

class CompactionTest(unittest.TestCase):
    def test_preserve_tokens_and_escapes(self):
        raw = b'{ "x": "a b \\" c", "n": 1.234567890123456789, "e": 1e-300, "z": -0.0 }\n'
        expected = b'{"x":"a b \\" c","n":1.234567890123456789,"e":1e-300,"z":-0.0}\n'
        self.assertEqual(compact(raw), expected)
        self.assertEqual(compact(expected), expected)

    def test_reject_invalid(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{bad'):
            with self.assertRaises(ValueError):
                compact(raw)

    def test_dry_run_and_cutoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "data/analysis/20261201/01-01.json"
            new = root / "data/analysis/20261214/01-01.json"
            for p in (old, new):
                p.parent.mkdir(parents=True)
                p.write_bytes(b'{ "x": 1 }\n')
            cutoff = dt.date(2026,12,14)
            dry = run(root, cutoff)
            self.assertEqual(dry["changed_files"], 1)
            self.assertEqual(old.read_bytes(), b'{ "x": 1 }\n')
            actual = run(root, cutoff, True)
            self.assertEqual(actual["saved_bytes"], dry["saved_bytes"])
            self.assertEqual(old.read_bytes(), b'{"x":1}\n')
            self.assertEqual(new.read_bytes(), b'{ "x": 1 }\n')
            self.assertEqual(run(root, cutoff)["changed_files"], 0)

    def test_bounded_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(3):
                p = root / "data/analysis/20261201" / f"01-0{i+1}.json"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'{ "x": 1 }\n')
            self.assertEqual(run(root, max_changes=2)["changed_files"], 2)
            self.assertEqual(run(root, apply=True, max_changes=2)["changed_files"], 2)
            self.assertEqual(run(root)["changed_files"], 1)

if __name__ == "__main__":
    unittest.main()
