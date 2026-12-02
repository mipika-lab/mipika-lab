"""Audit available official standard exhibition data for every venue using existing result cache."""
import datetime as dt
import json
import math
from collections import defaultdict
from pathlib import Path
from build_analysis import read_races

def audit(root, target):
    venues={v:dict(races=0,complete=0,partial=0,missing=0,measurements=0,latest=None) for v in range(1,25)}
    for day,race in read_races(root):
        if not target-dt.timedelta(days=365)<=day<target: continue
        row=venues[race["venue"]]
        row["races"]+=1
        n=sum(type(e.get("exhibition_time")) in (int,float) and math.isfinite(e["exhibition_time"]) and e["exhibition_time"]>0 for e in race["entries"])
        row["measurements"]+=n
        row["complete" if n==6 else "partial" if n else "missing"]+=1
        if n and (row["latest"] is None or day.isoformat()>row["latest"]): row["latest"]=day.isoformat()
    return venues

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("target",type=dt.date.fromisoformat)
    p.add_argument("--root",type=Path,default=Path(".local/results"))
    a=p.parse_args()
    rows=audit(a.root,a.target)
    print("EXHIBITION_COVERAGE",json.dumps(rows,ensure_ascii=False))
    if not all(r["complete"]>0 for r in rows.values()): raise SystemExit("Missing venue exhibition coverage")
