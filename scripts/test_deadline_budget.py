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
        timeouts = [int(n) for n in re.findall(r"opener\([^\n]+timeout=(\d+)\)", collector)]
        self.assertEqual(len(timeouts), 2)
        self.assertLessEqual(workers, 6)
        self.assertIn('range(1, 25)',collector)
        self.assertIn('cancellation_check_error',collector)
        self.assertIn('Deadline fetch elapsed=',collector)
        worst = ((48 + workers - 1) // workers) * (max(timeouts) + 0.5)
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

    def test_balanced_fetch_preserves_full_coverage_and_cancellations(self):
        from collect_deadlines import collect_all
        from datetime import date
        from urllib.parse import urlparse,parse_qs
        from collections import Counter
        from unittest.mock import MagicMock
        import threading
        seen=[]
        lock=threading.Lock()
        schedule="<tr><th>締切予定時刻</th>"+"<td>12:00</td>"*12+"</tr>"
        def opener(req,timeout):
            self.assertEqual(timeout,20)
            url=urlparse(req.full_url)
            venue=int(parse_qs(url.query)["jcd"][0])
            kind=url.path.split("/")[-1]
            with lock:seen.append((venue,kind))
            if kind=="racelist" and venue in (1,2):raise ValueError("missing")
            if kind=="resultlist" and venue==3:raise OSError("network")
            html=schedule if kind=="racelist" else "".join(f"<tr><td>{r}R</td><td>レース中止</td></tr>" for r in (range(1,13) if venue==1 else [2] if venue==4 else []))
            response=MagicMock()
            response.__enter__.return_value.read.return_value=html.encode()
            return response
        rows=collect_all(date(2026,12,15),opener,lambda _:None)
        self.assertEqual(Counter(seen),Counter((v,k) for v in range(1,25) for k in ("racelist","resultlist")))
        self.assertEqual(len(rows),24)
        self.assertEqual(rows["1"]["status"],"parsed")
        self.assertEqual(rows["1"]["cancelled_races"],list(range(1,13)))
        self.assertEqual(rows["2"]["status"],"unverified")
        self.assertIn("cancellation_check_error",rows["3"])
        self.assertIsNone(rows["4"]["races"]["2"])
        self.assertEqual(rows["4"]["races"]["1"],"12:00")

    def test_selective_refresh_requires_recent_full_scan_and_matching_programs(self):
        from collect_deadlines import selective_venues
        from datetime import datetime,date,timedelta,timezone
        import tempfile
        day=date(2026,12,15)
        now=datetime(2026,12,15,12,tzinfo=timezone(timedelta(hours=9)))
        inactive=dict(status="unverified",races={},error="Deadline row not recognized",cancelled_races=[])
        records={str(v):dict(inactive) for v in range(1,25)}
        records["3"]=dict(status="parsed",races={str(n):"12:00" for n in range(1,13)},cancelled_races=[])
        cached=dict(date=str(day),full_scan_at=now.isoformat(),venues=records)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for n in range(1,13):(folder/f"03-{n:02}.json").touch()
            self.assertEqual(selective_venues(cached,day,now,folder),{3})
            self.assertIsNone(selective_venues(cached,day,now+timedelta(minutes=30),folder))
            (folder/"06-01.json").touch()
            self.assertIsNone(selective_venues(cached,day,now,folder))
            (folder/"06-01.json").unlink()
            records["4"]["error"]="HTTP Error 403"
            self.assertIsNone(selective_venues(cached,day,now,folder))

    def test_selective_fetch_only_requests_selected_venues(self):
        from collect_deadlines import collect_all
        from datetime import date
        from unittest.mock import MagicMock
        from urllib.parse import parse_qs,urlparse
        seen=[]
        def opener(req,timeout):
            seen.append(int(parse_qs(urlparse(req.full_url).query)["jcd"][0]))
            response=MagicMock()
            response.__enter__.return_value.read.return_value=("<tr><th>締切予定時刻</th>"+"<td>12:00</td>"*12+"</tr>").encode()
            return response
        result=collect_all(date(2026,12,15),opener,lambda _:None,selected={3,6})
        self.assertEqual(sorted(seen),[3,3,6,6])
        self.assertEqual(set(result),{"3","6"})

if __name__ == "__main__":
    unittest.main()
