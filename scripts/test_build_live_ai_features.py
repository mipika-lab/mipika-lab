import unittest
from build_live_ai_features import features

class LiveFeaturesTests(unittest.TestCase):
    def test_empty_history_uses_only_program(self):
        program=dict(date="2026-12-04",venue=1,race=1,
            entries=[dict(lane=i,registration=str(1000+i),motor_number=i) for i in range(1,7)])
        rows=features(program,[],{})
        self.assertEqual(len(rows),6)
        self.assertTrue(all(r["prior_starts"]==0 for r in rows))
        self.assertTrue(all("won" not in r for r in rows))

if __name__=="__main__":unittest.main()
