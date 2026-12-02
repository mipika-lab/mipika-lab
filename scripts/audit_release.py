"""Read-only release audit: distinguish missing evidence from passed checks."""
import argparse
import datetime as dt
import json
from pathlib import Path
from validate_race_pairs import check

def audit(root, day, cache):
    root, cache = Path(root), Path(cache)
    stamp=day.strftime("%Y%m%d")
    base=Path(__file__).resolve().parents[1]
    reviewed=json.loads((base/"config/motor-cycles-reviewed-20261202.json").read_text())
    pending=json.loads((base/"config/motor-cycles-pending-20261202.json").read_text())["venues"]
    pair=check(root,str(day))
    venues={}
    for v in range(1,25):
        files=list((root/"programs"/stamp).glob(f"{v:02}-??.json"))
        venues[str(v)]={"program_races":len(files),"cycle_candidate":reviewed.get(str(v),pending.get(str(v))),"cycle_source_verified_by_audit":False}
    missing=[]
    for i in range(1,366):
        d=day-dt.timedelta(days=i)
        if not (cache/d.strftime("k%y%m%d.lzh")).is_file():
            missing.append(str(d))
    return {"date":str(day),"pairs":pair,"venues":venues,"archive_missing_dates":missing,"archive_present_days":365-len(missing),"archive_presence_is_not_validation":True,"release_verified":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("day",type=dt.date.fromisoformat)
    p.add_argument("--root",default="data")
    p.add_argument("--cache",default=".local/k-archives")
    p.add_argument("--output",type=Path,default=Path(".local/release-audit.json"))
    a=p.parse_args()
    result=audit(a.root,a.day,a.cache)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["pairs"]["passed"] else 1)
