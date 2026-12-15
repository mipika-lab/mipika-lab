"""Build local all-venue analysis from saved program/result archives. No network or deployment."""
import argparse
import datetime as dt
import json
import hashlib
from time import perf_counter
from racer_summary_cache import SummaryCache
from pathlib import Path
from parse_program import parse
from unpack_lzh import unpack_lzh
from build_analysis import build,read_races
from collect_results import atomic

def run(source,day,root,cycles_path=None,verify_cache=False):
    started=perf_counter()
    root=Path(root)
    source=Path(source)
    cycles={}
    if cycles_path:
        for key,value in json.loads(Path(cycles_path).read_text(encoding="utf-8")).items():
            v=int(key); start=dt.date.fromisoformat(value)
            if not 1<=v<=24 or start>day: raise ValueError("invalid verified motor cycle")
            cycles[v]=start
    raw=unpack_lzh(source,day.strftime("B%y%m%d.TXT")) if source.suffix.lower()==".lzh" else source.read_bytes()
    # Validate inputs before writing any analysis.
    phase=perf_counter()
    history=list(read_races(root/"results"))
    history_seconds=perf_counter()-phase
    parsed=parse(raw,day.isoformat())
    from select_motor_cycles import detect
    changes=detect(day,list(parsed.values()),cycles,Path(__file__).resolve().parent.parent/"data"/"programs")
    if changes:
        cycles.update(changes)
        snapshot=root/"motor-cycle-detected"/f"motor-cycles-reviewed-{day:%Y%m%d}.json"
        atomic(snapshot,(json.dumps({str(v):str(start) for v,start in changes.items()},indent=2)+"\n").encode())
        print("PROGRAM_MOTOR_RESET",json.dumps({str(v):str(start) for v,start in changes.items()}))
    programs=[(day,d) for d in parsed.values()]
    program_report={"date":day.isoformat(),"race_total":len(parsed),"race_counts":{str(v):sum(k[0]==v for k in parsed) for v in range(1,25)},"coverage":"archive_only_not_live"}
    calendars={}
    calendar_path=root/"meeting-calendars"/day.strftime("%Y%m%d.json")
    if calendar_path.exists():
        payload=json.loads(calendar_path.read_text(encoding="utf-8"))
        if payload.get("date")!=day.isoformat() or payload.get("reviewed") is not True:
            raise ValueError("meeting calendar not reviewed or wrong target date")
        for key, dates in payload["venues"].items():
            venue=int(key)
            if not 1<=venue<=24:
                raise ValueError("invalid meeting calendar venue")
            calendars[venue]={dt.date.fromisoformat(k):v for k,v in dates.items()}
            if any(type(v) is not int or not 1<=v<=15 for v in calendars[venue].values()):
                raise ValueError("invalid meeting day")
    roster_path=root/"racer-sex.json"
    if not roster_path.exists():
        roster_path=Path(__file__).resolve().parent.parent/"data"/"metadata"/"racer-sex.json"
    roster=json.loads(roster_path.read_text(encoding="utf-8")) if roster_path.exists() else None
    if roster is not None and (not isinstance(roster,dict) or any(not isinstance(k,str) or len(k)!=4 or not k.isdigit() or type(v) is not int or v not in (1,2) for k,v in roster.items())):
        raise ValueError("invalid racer sex roster")
    scripts=Path(__file__).resolve().parent
    version=hashlib.sha256(b''.join((scripts/name).read_bytes() for name in ('build_analysis.py','racer_summary_cache.py'))).hexdigest()
    summary_cache=SummaryCache(root/'racer-summary-cache'/'summaries.json',version)
    motor_cache=SummaryCache(root/'racer-summary-cache'/'motors.json',version)
    phase=perf_counter()
    records=list(build(programs,history,day,motor_cycles=cycles,meeting_calendars=calendars,racer_roster=roster,persistent_summary_cache=summary_cache,persistent_motor_cache=motor_cache))
    analysis_seconds=perf_counter()-phase
    # Explicit audit mode compares all target races with the exact same inputs.
    if verify_cache:
        audit_started=perf_counter()
        reference=list(build(programs,history,day,motor_cycles=cycles,meeting_calendars=calendars,racer_roster=roster))
        from analysis_cache_parity import compare
        report=compare(records,reference)
        # Exercise an actual disk round-trip in isolation, even on a cold runner.
        # Never replace the production cache until the audit has passed.
        import tempfile
        from analysis_cache_parity import validate_analysis
        with tempfile.TemporaryDirectory(prefix="analysis-cache-audit-") as tmp:
            warm_summary=SummaryCache(Path(tmp)/"summaries.json",version)
            warm_motor=SummaryCache(Path(tmp)/"motors.json",version)
            warm_summary.new=summary_cache.new.copy()
            warm_motor.new=motor_cache.new.copy()
            warm_summary.save()
            warm_motor.save()
            warm_summary=SummaryCache(warm_summary.path,version)
            warm_motor=SummaryCache(warm_motor.path,version)
            warm_started=perf_counter()
            warm=list(build(programs,history,day,motor_cycles=cycles,meeting_calendars=calendars,racer_roster=roster,persistent_summary_cache=warm_summary,persistent_motor_cache=warm_motor))
            warm_report=compare(warm,reference)
            warm_report.update(seconds=round(perf_counter()-warm_started,3),racer_hits=warm_summary.hits,racer_misses=warm_summary.misses,motor_hits=warm_motor.hits,motor_misses=warm_motor.misses)
            warm_report["passed"]=warm_report["passed"] and warm_summary.hits>0 and warm_motor.hits>0 and warm_summary.misses==0 and warm_motor.misses==0
        report["warm_cache"]=warm_report
        report["invariants"]=validate_analysis(records,day)
        report["passed"]=report["passed"] and warm_report["passed"] and report["invariants"]["passed"]
        report.update(date=day.isoformat(),reference_seconds=round(perf_counter()-audit_started,3),history_races=len(history),racer_cache_hits=summary_cache.hits,motor_cache_hits=motor_cache.hits)
        atomic(root/"reports"/f"analysis-cache-parity-{day:%Y%m%d}.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())
        print("ANALYSIS_CACHE_PARITY",json.dumps(report,ensure_ascii=False),flush=True)
        if not report["passed"]:raise ValueError("cached analysis differs from reference; publication blocked")
    if len(records)!=program_report["race_total"]: raise ValueError("program/analysis count mismatch; check old local snapshots")
    for folder in ("programs","analysis"):
        dest=root/folder/day.strftime("%Y%m%d")
        expected={f"{v:02}-{r:02}.json" for v,r in parsed}
        unexpected={p.name for p in dest.glob("??-??.json")}-expected
        if unexpected: raise ValueError(f"unexpected old snapshots in {folder}: {sorted(unexpected)}")
    for (v,r),d in parsed.items():
        atomic(root/"programs"/day.strftime("%Y%m%d")/f"{v:02}-{r:02}.json",(json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n").encode())
    for d in records:
        dest=root/"analysis"/day.strftime("%Y%m%d")/f'{d["venue"]:02}-{d["race"]:02}.json'
        atomic(dest,(json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n").encode())
    # Count distinct motors, not repeated race entries; retain reasons for missing scores.
    coverage={str(v):{"races":0,"motors":0,"rated":0,"insufficient_samples":0,"exchange_date_unverified":0,"other_unrated":0,"lap_used":0,"straight_used":0,"lap_available":0,"straight_available":0,"lap_samples":0,"straight_samples":0} for v in range(1,25)}
    seen=set()
    for record in records:
        v=record["venue"]
        counts=coverage[str(v)]
        counts["races"]+=1
        for entry in record["entries"]:
            key=(v,entry.get("motor_number"))
            if key in seen or type(key[1]) is not int or key[1]<=0:
                continue
            seen.add(key)
            counts["motors"]+=1
            motor_history=entry.get("motor_history") or {}
            rating=motor_history.get("ai_rating") or {}
            for metric,prefix in (("lap_time","lap"),("straight_time","straight")):
                samples=rating.get(metric+"_samples",0) or 0
                counts[prefix+"_samples"]+=samples
                counts[prefix+"_available"]+=int(samples>0)
            if rating.get("overall") is not None:
                counts["rated"]+=1
                counts["lap_used"]+=int("lap_time" in (rating.get("weights") or {}))
                counts["straight_used"]+=int("straight_time" in (rating.get("weights") or {}))
            elif motor_history.get("status")=="exchange_date_unverified":
                counts["exchange_date_unverified"]+=1
            elif rating.get("status")=="insufficient_samples":
                counts["insufficient_samples"]+=1
            else:
                counts["other_unrated"]+=1
    audit={"date":day.isoformat(),"venues":coverage}
    atomic(root/"reports"/f"motor-rating-coverage-{day:%Y%m%d}.json",(json.dumps(audit,ensure_ascii=False,indent=2)+"\n").encode())
    try:
        summary_cache.save()
        motor_cache.save()
    except OSError as exc:
        print("RACER_SUMMARY_CACHE_SAVE_FAILED",str(exc))
    timings={"history_read_seconds":round(history_seconds,3),"analysis_seconds":round(analysis_seconds,3),"total_seconds":round(perf_counter()-started,3),"history_races":len(history),"analysis_races":len(records),"motor_cache_hits":motor_cache.hits,"motor_cache_misses":motor_cache.misses,"racer_cache_hits":summary_cache.hits,"racer_cache_misses":summary_cache.misses}
    print("DAILY_BUILD_TIMING",json.dumps(timings))
    atomic(root/"reports"/f"build-timing-{day:%Y%m%d}.json",(json.dumps(timings)+"\n").encode())
    print("MOTOR_RATING_COVERAGE",json.dumps(audit,ensure_ascii=False))
    return {"date":day.isoformat(),"programs":program_report,"analysis_races":len(records),"historical_races_before_date":sum(date<day for date,_ in history),"verified_motor_cycle_venues":sorted(cycles),"reviewed_calendar_venues":sorted(calendars),"mode":"local_only","history_completeness":"not_verified"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("day",type=dt.date.fromisoformat)
    p.add_argument("--root",type=Path,default=Path(".local"))
    p.add_argument("--motor-cycles",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.source,a.day,a.root,a.motor_cycles),ensure_ascii=False,indent=2))
