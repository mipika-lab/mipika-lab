"""Validate program/analysis pairs before any publication; no network or writes."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path

def check(root, day):
    root=Path(root)
    stamp=dt.date.fromisoformat(day).strftime("%Y%m%d")
    programs={p.name:p for p in (root/"programs"/stamp).glob("??-??.json")}
    analyses={p.name:p for p in (root/"analysis"/stamp).glob("??-??.json")}
    errors=[]
    if not programs:
        errors.append("no programs")
    if programs.keys()!=analyses.keys():
        errors.append("program/analysis file sets differ")
    for name in sorted(programs.keys() & analyses.keys()):
        try:
            p=json.loads(programs[name].read_text(encoding="utf-8"))
            a=json.loads(analyses[name].read_text(encoding="utf-8"))
            venue,race=map(int,name[:-5].split("-"))
            if not 1<=venue<=24 or not 1<=race<=12:
                raise ValueError("invalid venue/race")
            for item in (p,a):
                if (item.get("schema_version"),item.get("date"),item.get("venue"),item.get("race"))!=(1,day,venue,race):
                    raise ValueError("identity mismatch")
                if sorted(e["lane"] for e in item["entries"])!=list(range(1,7)):
                    raise ValueError("invalid lanes")
            if a.get("history_end_exclusive")!=day:
                raise ValueError("history cutoff mismatch")
            if a.get("course_basis") not in ("actual_result_course","scheduled_lane_not_actual_entry"):
                raise ValueError("course basis mismatch")
            def identity(item):
                return sorted((e["lane"],str(e["registration"]),e.get("motor_number")) for e in item["entries"])
            if identity(p)!=identity(a):
                raise ValueError("entry mismatch")
            for e in a["entries"]:
                s=e.get("series_st")
                if s is None: continue
                for key,low,high in (("average_st",0,1),("average_rank",1,6)):
                    v=s.get(key)
                    if type(v) not in (int,float) or not math.isfinite(v) or not low<=v<=high:
                        raise ValueError("invalid meeting ST "+key)
                if type(s.get("samples")) is not int or s["samples"]<1:
                    raise ValueError("invalid meeting ST sample count")
                if s.get("scope") not in ("before_target_race","through_previous_day","through_confirmed_prefix"):
                    raise ValueError("invalid meeting ST cutoff")
        except (ValueError,TypeError,KeyError,AttributeError,OSError) as exc:
            errors.append(f"{name}: {exc}")
    return dict(date=day,program_races=len(programs),analysis_races=len(analyses),
                passed=not errors,errors=errors,scope="pair_content_only_not_publication_permission_or_live_coverage")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("day")
    p.add_argument("--root",type=Path,default=Path(".local"))
    a=p.parse_args()
    report=check(a.root,a.day)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report["passed"] else 1)
