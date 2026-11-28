"""Collect announced races only; run once per invocation."""
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
JST = ZoneInfo("Asia/Tokyo")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=dt.datetime.now(JST).date().isoformat())
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--include-closed", action="store_true")
    args = p.parse_args()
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
            if args.include_closed or deadline > now:
                targets.append((deadline, venue, race))
    targets.sort()
    print(f"Targets: {len(targets)}", flush=True)
    failed = 0
    for _, venue, race in targets:
        print(f"{day} {venue:02d}-{race:02d}", flush=True)
        if args.dry_run:
            continue
        try:
            result = subprocess.run(["php", str(ROOT / "scripts/collect_odds_v2.php"), day.isoformat(), str(venue), str(race)], cwd=ROOT, timeout=90)
            failed += int(result.returncode != 0)
        except subprocess.TimeoutExpired:
            failed += 1
        time.sleep(1)
    print(f"Failed: {failed}/{len(targets)}", flush=True)
    return int(failed > 0)

if __name__ == "__main__":
    raise SystemExit(main())
