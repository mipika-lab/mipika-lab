"""Guard the live workflow against the observed 120-second deadline cutoff."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DeadlineBudgetTests(unittest.TestCase):
    def test_full_venue_fetch_has_headroom(self):
        collector = (ROOT / "scripts/collect_deadlines.py").read_text()
        workflow = (ROOT / ".github/workflows/race-conditions.yml").read_text()
        workers = int(re.search(r"ThreadPoolExecutor\(max_workers=(\d+)\)", collector)[1])
        timeouts = [int(n) for n in re.findall(r"urlopen\([^\n]+timeout=(\d+)\)", collector)]
        self.assertEqual(len(timeouts), 2)
        self.assertLessEqual(workers, 6)
        self.assertIn('range(1, 25)',collector)
        self.assertIn('cancellation_check_error',collector)
        self.assertIn('Deadline fetch elapsed=',collector)
        worst = ((24 + workers - 1) // workers) * (sum(timeouts) + 1)
        cutoff = int(re.search(r"timeout --kill-after=10 (\d+) python -u scripts/collect_deadlines.py", workflow)[1])
        self.assertGreaterEqual(cutoff, worst + 30)
        # Optional AI must not start a second full venue fetch under the writer lock.
        outer, refresh, budget = map(int, re.search(r"timeout --kill-after=5 (\d+) python scripts/publish_integrated_ai.py --shared-deadlines-only --refresh-timeout (\d+) --budget (\d+)", workflow).groups())
        self.assertEqual(refresh, 1)
        self.assertGreaterEqual(budget, 30)
        self.assertGreater(outer, budget)
        self.assertLessEqual(outer, 90)

    def test_watchdog_fast_path_preserves_validation(self):
        workflow = (ROOT / ".github/workflows/race-conditions.yml").read_text()
        self.assertIn("github.event_name == 'pull_request' || github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && (inputs.watchdog != true || inputs.unified != true || inputs.pilot == true))", workflow)
        self.assertIn("Verify production collector startup", workflow)
        self.assertIn("needs.test.result == 'skipped'", workflow)
        self.assertIn("python scripts/test_race_collection_watchdog.py", workflow)

    def test_ai_published_before_optional_results(self):
        workflow = (ROOT / ".github/workflows/race-conditions.yml").read_text()
        ai = workflow.index("python scripts/publish_integrated_ai.py --shared-deadlines-only")
        results = workflow.index("python scripts/collect_live_results.py", ai)
        self.assertIn("bash scripts/publish-race-priority.sh", workflow[ai:results])

if __name__ == "__main__":
    unittest.main()
