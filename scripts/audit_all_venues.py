"""Audit local race data coverage for all 24 venues. No network access."""
import argparse
import json
from pathlib import Path
from datetime import date

def audit(root, day):
    date.fromisoformat(day)
    root=Path(root)
    ymd=day.replace("-","")
    deadline_path=root/"deadlines"/f"{ymd}.json"
    deadlines=json.loads(deadline_path.read_text(encoding="utf-8")) if deadline_path.exists() else {}
    if deadlines.get("date")!=day: deadlines={}
    out=[]
    for venue in range(1,25):
        v=deadlines.get("venues",{}).get(str(venue),{})
        expected=set()
        known=v.get("status")=="parsed" and not v.get("cancellation_check_error") and isinstance(v.get("cancelled_races"),list)
        if known:
            expected={int(r) for r,t in v.get("races",{}).items() if str(r).isdigit() and 1<=int(r)<=12 and isinstance(t,str)}-set(v["cancelled_races"])
        item={"venue":venue,"schedule_known":known,"expected_races":sorted(expected),"datasets":{}}
        for dataset in ("programs","analysis","exhibition","odds_v2"):
            valid=[]; invalid=[]
            for race in range(1,13):
                p=root/dataset/ymd/f"{venue:02d}-{race:02d}.json"
                if not p.exists(): continue
                try:
                    d=json.loads(p.read_text(encoding="utf-8"))
                    if d.get("date")!=day or d.get("venue")!=venue or d.get("race")!=race:
                        raise ValueError("identity mismatch")
                    valid.append(race)
                except (ValueError,TypeError,AttributeError,OSError):
                    invalid.append(race)
            item["datasets"][dataset]={"identity_matched":valid,"invalid":invalid,"missing_expected":sorted(expected-set(valid)) if known else None}
        out.append(item)
    return {"date":day,"scope":"file_identity_only_not_content_or_live_validation","venues":out}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("day")
    p.add_argument("--root",type=Path,default=Path("data"))
    a=p.parse_args()
    print(json.dumps(audit(a.root,a.day),ensure_ascii=False,indent=2))
