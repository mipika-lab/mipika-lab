"""Private AI performance report. Never publish this output to GitHub Pages."""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
from judge_ai_prediction import judge

def summarize(prediction_root, result_root, end_date, days=None):
    counts=collections.defaultdict(lambda:dict(races=0,main=0,upset=0))
    for path in sorted(prediction_root.glob("????????/??-??.json")):
        try:
            pred=json.loads(path.read_text(encoding="utf-8"))
            date=dt.date.fromisoformat(pred["date"])
            if date>end_date or (days is not None and date<=end_date-dt.timedelta(days=days)):
                continue
            if path.parent.name!=date.strftime("%Y%m%d") or path.stem!=f'{pred["venue"]:02}-{pred["race"]:02}':
                continue
            observed=dt.datetime.fromisoformat(pred["observed_at"])
            deadline=dt.datetime.fromisoformat(pred["deadline"])
            if observed.tzinfo is None or deadline.tzinfo is None or observed>=deadline or pred.get("status")!="pre_deadline_prediction":
                continue
            result_path=result_root/path.relative_to(prediction_root)
            if not result_path.is_file():continue
            result=json.loads(result_path.read_text(encoding="utf-8"))
            outcome=judge(pred,result)
            if outcome["status"]!="confirmed":continue
            for key in ("all",f'venue_{pred["venue"]:02}'):
                c=counts[key]
                c["races"]+=1
                if outcome["hit_group"]=="main":c["main"]+=1
                if outcome["hit_group"]=="upset":c["upset"]+=1
        except (ValueError,KeyError,TypeError,OSError,AttributeError):
            continue
    return {key:dict(**c,main_pct=round(c["main"]/c["races"]*100,2),
                       upset_pct=round(c["upset"]/c["races"]*100,2),
                       total_pct=round((c["main"]+c["upset"])/c["races"]*100,2))
            for key,c in sorted(counts.items()) if c["races"]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",type=Path,default=Path(".local/ai-predictions"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--date",type=dt.date.fromisoformat,default=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date())
    p.add_argument("--days",type=int)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.days is not None and a.days<1:p.error("days must be positive")
    report=dict(date=a.date.isoformat(),days=a.days,metrics=summarize(a.predictions,a.results,a.date,a.days))
    # Refuse writing private stats under any public data directory.
    dest=a.output.resolve()
    repo=Path(__file__).resolve().parent.parent
    if dest.is_relative_to((repo/"data").resolve()) or dest.is_relative_to(repo.resolve()) and not dest.is_relative_to((repo/".local").resolve()):
        p.error("Private report must stay outside public repository paths (use .local/)")
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Private AI report:",dest,"confirmed races:",report["metrics"].get("all",{}).get("races",0))

if __name__=="__main__":
    main()
