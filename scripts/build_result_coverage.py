"""Summarize local official archive results without exposing individual raw records."""
import datetime as dt
import json
from pathlib import Path

def build(root,day):
    venues={str(v):[] for v in range(1,25)}
    for p in sorted((root/day.replace("-","")).glob("??-??.json")):
        try:
            d=json.loads(p.read_text())
            v,r=d["venue"],d["race"]
            if type(v) is not int or type(r) is not int or not 1<=v<=24 or not 1<=r<=12 or d["date"]!=day or p.stem!=f"{v:02}-{r:02}":continue
            venues[str(v)].append(r)
        except (ValueError,KeyError,TypeError,OSError):continue
    return {"date":day,"races":sum(len(x) for x in venues.values()),"venues":venues,"scope":"saved_archive_records_only"}

if __name__=="__main__":
    root=Path(".local/results")
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    reports=[build(root,(today-dt.timedelta(days=i)).isoformat()) for i in range(1,15)]
    dest=Path(".local/reports/result-coverage.json")
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(reports,ensure_ascii=False,indent=2)+"\n")
    print("Result coverage:",json.dumps([{ "date":r["date"],"races":r["races"]} for r in reports]))
