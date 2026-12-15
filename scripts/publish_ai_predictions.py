"""Publish only confirmed, immutable pre-deadline predictions and optional official judgments."""
import argparse
import datetime as dt
import json
from pathlib import Path
from judge_ai_prediction import judge, valid_pick

def build(prediction_dir, result_dir, day, exclude=None, judge_results=True):
    exclude=exclude or set()
    items=[]
    for path in sorted((prediction_dir/day.replace("-","")).glob("??-??.json")):
        if tuple(map(int,path.stem.split("-"))) in exclude:continue
        try:
            prediction=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,ValueError) as exc:
            print("Skipping unreadable prediction",path.name,str(exc),flush=True)
            continue
        if not isinstance(prediction,dict):
            continue
        if prediction.get("date")!=day or prediction.get("status")!="pre_deadline_prediction":
            continue
        try:
            observed=dt.datetime.fromisoformat(prediction["observed_at"])
            deadline=dt.datetime.fromisoformat(prediction["deadline"])
        except (ValueError,KeyError,TypeError):
            continue
        if observed.tzinfo is None or deadline.tzinfo is None or observed>=deadline:
            continue
        main=prediction.get("main",[])
        upset=prediction.get("upset",[])
        if not isinstance(main,list) or not isinstance(upset,list):
            continue
        if len(main)!=6 or len(upset)!=4 or any(not valid_pick(p) for p in main+upset) or len(set(main+upset))!=10:
            continue
        venue,race=prediction.get("venue"),prediction.get("race")
        if type(venue)!=int or type(race)!=int or not 1<=venue<=24 or not 1<=race<=12 or path.name!=f"{venue:02}-{race:02}.json":
            continue
        item=dict(date=day,venue=venue,race=race,main=main,upset=upset,observed_at=prediction["observed_at"],
                  features=prediction.get("features",{}))
        if isinstance(prediction.get("explanation"),str):
            item["explanation"]=prediction["explanation"][:500]
        result_path=result_dir/day.replace("-","")/path.name
        if judge_results and result_path.is_file():
            # A malformed result must not prevent publication of verified predictions.
            # Public feed never exposes judgment, payouts or performance.
            try:
                result=json.loads(result_path.read_text(encoding="utf-8"))
                judge(prediction,result)
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
                print("Optional AI judgment unavailable",path.name,str(exc),flush=True)
        items.append(item)
    return dict(date=day,source="verified_pre_deadline_predictions_only",predictions=items)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date",type=dt.date.fromisoformat)
    p.add_argument("--predictions",type=Path,default=Path(".local/ai-predictions"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--output",type=Path,default=Path("data/ai-predictions"))
    a=p.parse_args()
    report=build(a.predictions,a.results,a.date.isoformat())
    a.output.mkdir(parents=True,exist_ok=True)
    dest=a.output/(a.date.strftime("%Y%m%d")+".json")
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Published",len(report["predictions"]),"verified AI predictions to",dest)

if __name__=="__main__":
    main()
