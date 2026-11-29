"""Collect announced races only; run once per invocation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
from pathlib import Path
import subprocess
import time
from check_odds_v2 import check
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
JST = ZoneInfo("Asia/Tokyo")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=dt.datetime.now(JST).date().isoformat())
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--include-closed", action="store_true")
    p.add_argument("--within-minutes", type=int, default=None)
    args = p.parse_args()
    if args.within_minutes is not None and (args.within_minutes <= 0 or args.include_closed):
        p.error("--within-minutes requires a positive value and excludes closed races")
    day = dt.date.fromisoformat(args.date)
    data = json.loads((ROOT / "data/deadlines" / (day.strftime("%Y%m%d") + ".json")).read_text())
    if data.get("date") != day.isoformat():
        raise ValueError("Deadline date mismatch")
    targets = []
    now = dt.datetime.now(JST)
    for venue in range(1, 25):
        record = data.get("venues", {}).get(str(venue), {})
        if record.get("status") != "parsed":
            continue
        for race in range(1, 13):
            value = record.get("races", {}).get(str(race))
            if not value:
                continue
            try:
                deadline = dt.datetime.combine(day, dt.time.fromisoformat(value), JST)
            except ValueError:
                continue
            if args.within_minutes is not None and deadline > now + dt.timedelta(minutes=args.within_minutes):
                continue
            if args.include_closed or deadline > now:
                targets.append((deadline, venue, race))
    targets.sort()
    print(f"Targets: {len(targets)}", flush=True)
    failed = 0
    coverage = {}
    def collect(target):
        deadline, venue, race = target
        key = f"{venue:02d}-{race:02d}"
        validation = None
        print(f"{day} {venue:02d}-{race:02d}", flush=True)
        success = False
        reason = "unknown"
        attempts = 0
        for attempt in range(1, 4):
            if not args.include_closed and deadline <= dt.datetime.now(JST):
                reason = "deadline_passed"
                print("Deadline passed; skipping remaining attempts", flush=True)
                break
            try:
                attempts += 1
                result = subprocess.run(["php", str(ROOT / "scripts/collect_odds_v2.php"), day.isoformat(), str(venue), str(race)], cwd=ROOT, timeout=90, capture_output=True, text=True)
                print(result.stdout, end="", flush=True)
                print(result.stderr, end="", flush=True)
                reason = "empty_odds_unverified" if "No valid odds" in result.stderr.splitlines() else "collector_error"
                if result.returncode == 0:
                    snapshot_path = ROOT / "data/odds_v2" / day.strftime("%Y%m%d") / f"{venue:02d}-{race:02d}.json"
                    snapshot = json.loads(snapshot_path.read_text())
                    validation = check(snapshot)
                    if snapshot.get("is_fixed") is False and validation["status"] == "incomplete":
                        validation = {**validation, "status": "live_partial", "validation_status": "incomplete"}
                    print("Coverage:", validation["status"], flush=True)
                    success = True
                    break
            except (OSError, ValueError, KeyError) as error:
                reason = "snapshot_validation_error"
                print(f"Snapshot validation failed: {error}", flush=True)
            except subprocess.TimeoutExpired:
                reason = "timeout"
                print("Collector timed out", flush=True)
            print(f"Attempt {attempt}/3 failed: {venue:02d}-{race:02d}", flush=True)
            if attempt < 3:
                time.sleep(5 * attempt)
        if not success:
            validation = {"status": reason, "attempts": attempts}
        time.sleep(1)
        return key, validation, success
    if args.dry_run:
        for deadline, venue, race in targets:
            print(f"{day} {venue:02d}-{race:02d}", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for key, validation, success in pool.map(collect, targets):
                coverage[key] = validation
                failed += int(not success)
    if not args.dry_run:
        report_path = ROOT / "data/odds_v2" / day.strftime("%Y%m%d") / ("collection-coverage.json" if args.within_minutes is None else f"priority-{args.within_minutes}m-coverage.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        temp = report_path.with_suffix(".tmp")
        temp.write_text(json.dumps({"date":day.isoformat(),"targets":len(targets),"failed":failed,"races":coverage},ensure_ascii=False))
        temp.replace(report_path)
    print(f"Failed: {failed}/{len(targets)}", flush=True)
    return int(failed > 0)

if __name__ == "__main__":
    raise SystemExit(main())
