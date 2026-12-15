"""Recover missing historical official combinations from already imported result cards."""
import argparse
import datetime as dt
import json
from pathlib import Path
from judge_ai_prediction import valid_pick
from validate_shared_publication import validate

def reconcile(predictions, results, existing, staging, today, days=30, deadlines=None):
    report={"days":[],"added":0,"unresolved":0,"cancelled":0}
    for feed in sorted(predictions.glob("????????.json")):
        day=dt.datetime.strptime(feed.stem,"%Y%m%d").date()
        if not today-dt.timedelta(days=days)<=day<today:
            continue
        date=str(day)
        payload=json.loads(feed.read_text())
        if payload["date"]!=date:raise ValueError("Prediction date mismatch")
        dest=existing/feed.stem/"official-results.json"
        old=json.loads(dest.read_text()) if dest.exists() else []
        index={(r["venue"],r["race"]):r for r in old}
        added=[]
        missing=[]
        cancelled=[]
        schedule_path=deadlines/(feed.stem+".json") if deadlines is not None else None
        schedule=json.loads(schedule_path.read_text()) if schedule_path is not None and schedule_path.is_file() else {}
        venues=schedule.get("venues",{}) if schedule.get("date")==date else {}
        for pred in payload["predictions"]:
            v,r=pred["venue"],pred["race"]
            if pred["date"]!=date or type(v)!=int or type(r)!=int or not 1<=v<=24 or not 1<=r<=12:raise ValueError("Invalid prediction identity")
            venue=venues.get(str(v),{})
            is_cancelled=venue.get("status")=="parsed" and not venue.get("cancellation_check_error") and r in venue.get("cancelled_races",[])
            if is_cancelled:
                if (v,r) in index:raise ValueError("Confirmed result conflicts with cancellation: "+str((date,v,r)))
                cancelled.append({"venue":v,"race":r})
                continue
            path=results/feed.stem/f"{v:02}-{r:02}.json"
            if not path.is_file():
                if (v,r) not in index:missing.append({"venue":v,"race":r,"reason":"archive_card_missing"})
                continue
            card=json.loads(path.read_text())
            if (card["date"],card["venue"],card["race"])!=(date,v,r):raise ValueError("Result card identity mismatch")
            tri=card.get("trifecta") or {}
            combo=tri.get("combination")
            if not valid_pick(combo) or tri.get("status")=="not_established":
                if (v,r) not in index:missing.append({"venue":v,"race":r,"reason":"trifecta_unconfirmed"})
                continue
            row=dict(date=date,venue=v,race=r,combination=combo)
            if (v,r) in index:
                if index[v,r]!=row:raise ValueError("Conflicting confirmed result: "+str((date,v,r)))
                continue
            added.append(row)
            index[v,r]=row
        if added:
            out=staging/feed.stem/"official-results.json"
            out.parent.mkdir(parents=True,exist_ok=True)
            out.write_text(json.dumps(added,ensure_ascii=False,indent=2)+"\n")
        report["days"].append(dict(date=date,added=len(added),unresolved=missing,cancelled=cancelled))
        report["added"]+=len(added)
        report["unresolved"]+=len(missing)
        report["cancelled"]+=len(cancelled)
    if report["added"]:validate(staging)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",type=Path,default=Path("data/ai-predictions"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--existing",type=Path,default=Path("data/shared-result-outputs"))
    p.add_argument("--deadlines",type=Path,default=Path("data/deadlines"))
    p.add_argument("--staging",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    report=reconcile(a.predictions,a.results,a.existing,a.staging,today,deadlines=a.deadlines)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    print("HISTORICAL_RESULT_RECONCILIATION",json.dumps(report))
