"""Plan exhibition collection locally; no network access or publication."""
import datetime as dt
import argparse
import json
from pathlib import Path
JST=dt.timezone(dt.timedelta(hours=9))

def plan(deadlines, programs, now, window_minutes=15):
    if now.tzinfo is None: raise ValueError("timezone required")
    now=now.astimezone(JST)
    day=now.date().isoformat()
    collected=dt.datetime.fromisoformat(deadlines["collected_at"])
    if collected.tzinfo is None or deadlines["date"]!=day or not 0<=(now-collected).total_seconds()<=300:
        raise ValueError("stale deadline snapshot")
    if not 1<=window_minutes<=30: raise ValueError("invalid window")
    targets=[]
    for venue in range(1,25):
        v=deadlines["venues"].get(str(venue),{})
        cancelled=v.get("cancelled_races")
        if v.get("status")!="parsed" or v.get("cancellation_check_error") or not isinstance(cancelled,list): continue
        for race in range(1,13):
            if race in cancelled: continue
            t=v.get("races",{}).get(str(race))
            if not isinstance(t,str): continue
            try: deadline=dt.datetime.combine(now.date(),dt.time.fromisoformat(t),JST)
            except ValueError: continue
            if not 0<(deadline-now).total_seconds()<=window_minutes*60: continue
            p=programs.get((venue,race),{})
            if p.get("schema_version")!=1 or (p.get("date"),p.get("venue"),p.get("race"))!=(day,venue,race): continue
            entries=p.get("entries",[])
            if not isinstance(entries,list) or len(entries)!=6 or any(not isinstance(e,dict) for e in entries): continue
            if {e.get("lane") for e in entries}!=set(range(1,7)): continue
            if any(not str(e.get("registration","")).isdigit() or type(e.get("motor_number")) is not int or e["motor_number"]<=0 for e in entries): continue
            targets.append(dict(date=day,venue=venue,race=race,deadline=t))
    return sorted(targets,key=lambda x:(x["deadline"],x["venue"],x["race"]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("deadlines",type=Path)
    p.add_argument("program_directory",type=Path)
    a=p.parse_args()
    programs={}
    for f in a.program_directory.glob("??-??.json"):
        d=json.loads(f.read_text(encoding="utf-8"))
        programs[(d["venue"],d["race"])]=d
    targets=plan(json.loads(a.deadlines.read_text(encoding="utf-8")),programs,dt.datetime.now(JST))
    print(json.dumps({"mode":"dry_run","targets":targets},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
