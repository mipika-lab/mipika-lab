"""Local collection batch planner. Network access remains disabled."""
import argparse
import datetime as dt
import json
from pathlib import Path
from plan_exhibition import plan,JST

def pending(targets, output, now):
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
                    and observed.tzinfo is not None and observed.date()==now.astimezone(JST).date()
                    and observed<=now and observed<deadline
                    and isinstance(d.get("entries"),list) and len(d["entries"])==6
                    and {e["lane"] for e in d["entries"]}==set(range(1,7))
                    and d.get("entry",{}).get("status") in ("order_only","verified")):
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
    todo=pending(targets,a.output,now)
    print(json.dumps({"mode":"dry_run","eligible":len(targets),"skipped":len(targets)-len(todo),"pending":todo},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
