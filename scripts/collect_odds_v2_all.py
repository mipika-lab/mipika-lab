"""Collect announced races only; run once per invocation."""
import argparse
import fcntl
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
from pathlib import Path
import subprocess
import time
from check_odds_v2 import check
from official_zero_odds_v2 import fetch_zero, build_supplement
from zoneinfo import ZoneInfo
from odds_lanes_v2 import lane

ROOT = Path(__file__).resolve().parents[1]
JST = ZoneInfo("Asia/Tokyo")

def refresh_interval(seconds_left):
    return 30 if seconds_left <= 300 else 60 if seconds_left <= 900 else 180 if seconds_left <= 1800 else 300

def staggered_interval(seconds_left, venue, race):
    interval = refresh_interval(seconds_left)
    # Stable race-specific early refresh; never extend the original interval.
    slots = {30: 1, 60: 2, 180: 4, 300: 6}[interval]
    return interval - 30 * ((venue * 13 + race * 7) % slots)

def is_due(path, now, deadline, day, venue, race, stagger=False):
    try:
        snapshot = json.loads(path.read_text())
        if (snapshot['date'], snapshot['venue'], snapshot['race']) != (day.isoformat(), venue, race):
            return True
        age = (now - dt.datetime.fromisoformat(snapshot['checked_at'])).total_seconds()
        interval = (staggered_interval((deadline - now).total_seconds(), venue, race)
                    if stagger else refresh_interval((deadline - now).total_seconds()))
        return age < 0 or age >= interval
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return True

def current_deadline(root, day, venue, race, now):
    """Re-read the atomic schedule before each network attempt."""
    if day != now.date():
        return None
    try:
        data=json.loads((root/'data/deadlines'/day.strftime('%Y%m%d')).with_suffix('.json').read_text())
        if data.get('date')!=day.isoformat(): return None
        record=data['venues'][str(venue)]
        if record.get('status')!='parsed' or race in record.get('cancelled_races',[]): return None
        value=record['races'].get(str(race))
        return dt.datetime.combine(day,dt.time.fromisoformat(value),JST) if value else None
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return None

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=dt.datetime.now(JST).date().isoformat())
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--workers", type=int, choices=range(1,6), default=4, help="Bounded race concurrency; default remains four")
    p.add_argument("--include-closed", action="store_true")
    p.add_argument("--within-minutes", type=int, default=None)
    p.add_argument("--due-only", action="store_true")
    p.add_argument("--lane", choices=("priority","background"), default=None)
    p.add_argument("--max-targets", type=int, choices=range(1,289), default=None)
    p.add_argument('--supplement', action='store_true', help='Experimental separate official observations')
    args = p.parse_args()
    if args.lane and args.include_closed:
        p.error("--lane excludes closed races")
    if args.due_only and args.include_closed:
        p.error("--due-only excludes closed races")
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
            if args.lane and lane(now,deadline)!=args.lane:
                continue
            if args.within_minutes is not None and deadline > now + dt.timedelta(minutes=args.within_minutes):
                continue
            if args.include_closed or deadline > now:
                path = ROOT / "data/odds_v2" / day.strftime("%Y%m%d") / f"{venue:02d}-{race:02d}.json"
                if not args.due_only or is_due(path, now, deadline, day, venue, race, stagger=True):
                    targets.append((deadline, venue, race))
    targets.sort()
    if args.max_targets is not None:
        targets=targets[:args.max_targets]
    print(f"Targets: {len(targets)}", flush=True)
    failed = 0
    coverage = {}
    def collect_locked(target):
        deadline, venue, race = target
        key = f"{venue:02d}-{race:02d}"
        validation = None
        print(f"{day} {venue:02d}-{race:02d}", flush=True)
        success = False
        reason = "unknown"
        attempts = 0
        for attempt in range(1, 4):
            if not args.include_closed:
                revised=current_deadline(ROOT,day,venue,race,dt.datetime.now(JST))
                if revised is None:
                    return key, {"status":"schedule_unavailable_or_cancelled","attempts":attempts}, True
                deadline=revised
                if args.within_minutes is not None and deadline>dt.datetime.now(JST)+dt.timedelta(minutes=args.within_minutes):
                    return key, {"status":"deadline_postponed","attempts":attempts}, True
            if args.lane and lane(dt.datetime.now(JST),deadline)!=args.lane:
                return key, {"status":"lane_changed","attempts":attempts}, True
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
                    if args.supplement and snapshot.get('is_fixed') is False:
                        missing={k:v for k,v in validation['missing'].items() if v}
                        evidence={'observed':{},'observed_at':{}}
                        errors={}
                        groups=[g for g in ({'win','place'},{'exacta','quinella'},{'quinella_place'},{'trio'},{'trifecta'}) if g.intersection(missing)]
                        # Keep additional HTTP requests bounded by the outer four-race pool.
                        for group in groups:
                            try:
                                part=fetch_zero(day.isoformat(),venue,race,group)
                                for field in evidence: evidence[field].update(part[field])
                            except Exception as error:
                                errors[','.join(sorted(group))]=str(error)
                        supplement=build_supplement(missing,evidence)
                        remaining={k:sorted(set(v)-set(supplement.get(k,{}))) for k,v in missing.items()}
                        snapshot['official_supplement']=supplement
                        snapshot['supplement_errors']=errors
                        temp=snapshot_path.with_suffix('.supplement.tmp')
                        temp.write_text(json.dumps(snapshot,ensure_ascii=False))
                        temp.replace(snapshot_path)
                        validation['supplement_uncovered']=sum(map(len,remaining.values()))
                        validation['supplement_errors']=errors
                        validation['supplement_numeric_count']=sum(e['status']=='numeric' for entries in supplement.values() for e in entries.values())
                        validation['supplement_status']='covered_separate_observations' if not errors and not any(remaining.values()) and not any(validation['unexpected'].values()) else 'review'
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
    def collect(target):
        deadline,venue,race=target
        key=f"{venue:02d}-{race:02d}"
        lockdir=ROOT/'data/odds_locks_v2'/day.strftime('%Y%m%d')
        lockdir.mkdir(parents=True,exist_ok=True)
        with (lockdir/(key+'.lock')).open('a') as lock:
            try:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                return key,{"status":"busy_deferred","attempts":0},True
            if args.due_only:
                path=ROOT/'data/odds_v2'/day.strftime('%Y%m%d')/(key+'.json')
                if not is_due(path,dt.datetime.now(JST),deadline,day,venue,race,stagger=True):
                    return key,{"status":"already_refreshed","attempts":0},True
            return collect_locked(target)
    if args.dry_run:
        for deadline, venue, race in targets:
            print(f"{day} {venue:02d}-{race:02d}", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for key, validation, success in pool.map(collect, targets):
                coverage[key] = validation
                failed += int(not success)
    if not args.dry_run:
        report_path = ROOT / "data/odds_v2" / day.strftime("%Y%m%d") / ((args.lane+"-" if args.lane else "") + ("due-" if args.due_only else "") + ("collection-coverage.json" if args.within_minutes is None else f"priority-{args.within_minutes}m-coverage.json"))
        report_path.parent.mkdir(parents=True, exist_ok=True)
        temp = report_path.with_suffix(".tmp")
        temp.write_text(json.dumps({"date":day.isoformat(),"targets":len(targets),"failed":failed,"races":coverage},ensure_ascii=False))
        temp.replace(report_path)
    print(f"Failed: {failed}/{len(targets)}", flush=True)
    return int(failed > 0)

if __name__ == "__main__":
    raise SystemExit(main())
