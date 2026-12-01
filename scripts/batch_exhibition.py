"""Local collection batch planner. Network access remains disabled."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
from plan_exhibition import plan,JST

def valid_order(e):
    if not isinstance(e,dict): return False
    order=e.get("order")
    if not isinstance(order,list) or len(order)!=6 or any(type(n) is not int for n in order) or set(order)!=set(range(1,7)): return False
    slow=e.get("slow_count")
    return (e.get("status")=="order_only" and slow is None) or (e.get("status")=="verified" and type(slow) is int and 0<=slow<=6)

def valid_cached_entries(d,p):
    expected={e["lane"]:e for e in p.get("entries",[])}
    if set(expected)!=set(range(1,7)): return False
    for e in d["entries"]:
        x=expected[e["lane"]]
        t=e.get("exhibition_time")
        if str(e.get("registration"))!=str(x.get("registration")) or e.get("motor_number")!=x.get("motor_number"): return False
        if type(t) not in (int,float) or not math.isfinite(t) or t<=0: return False
    return True

def pending(targets, output, now, programs):
    result=[]
    for t in targets:
        path=output/t["date"].replace("-","")/f'{t["venue"]:02}-{t["race"]:02}.json'
        if path.exists():
            try:
                d=json.loads(path.read_text(encoding="utf-8"))
                observed=dt.datetime.fromisoformat(d["observed_at"])
                deadline=dt.datetime.combine(dt.date.fromisoformat(t["date"]),dt.time.fromisoformat(t["deadline"]),JST)
                if (d.get("schema_version")==1 and d.get("source")=="official_pre_race"
                    and all(d.get(k)==t[k] for k in ("date","venue","race"))
                    and observed.tzinfo is not None and observed.astimezone(JST).date()==now.astimezone(JST).date()
                    and observed<=now and observed<deadline
                    and isinstance(d.get("entries"),list) and len(d["entries"])==6
                    and {e["lane"] for e in d["entries"]}==set(range(1,7))
                    and valid_cached_entries(d,programs.get((t["venue"],t["race"]),{}))
                    and valid_order(d.get("entry"))):
                    continue
            except (ValueError,TypeError,KeyError,OSError,AttributeError):
                pass
        result.append(t)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("deadlines",type=Path)
    p.add_argument("program_directory",type=Path)
    p.add_argument("--output",type=Path,default=Path(".local/exhibition"))
    a=p.parse_args()
    now=dt.datetime.now(JST)
    programs={}
    for f in a.program_directory.glob("??-??.json"):
        d=json.loads(f.read_text(encoding="utf-8"))
        programs[(d["venue"],d["race"])]=d
    targets=plan(json.loads(a.deadlines.read_text(encoding="utf-8")),programs,now)
    todo=pending(targets,a.output,now,programs)
    print(json.dumps({"mode":"dry_run","eligible":len(targets),"skipped":len(targets)-len(todo),"pending":todo},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
