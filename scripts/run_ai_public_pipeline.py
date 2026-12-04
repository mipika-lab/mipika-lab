"""Run saved-snapshot AI batch and publish ONLY public picks.

Requires pre-existing official snapshots and results. Does not scrape, poll,
publish accuracy statistics, or silently invent missing races.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from batch_live_ai_predictions import batch
from create_ai_prediction import JST
from publish_ai_predictions import build

def run_pipeline(day,programs,snapshots,results,cycles,predictions,public,now,deadlines=None):
    if day!=now.astimezone(JST).date():
        raise ValueError("Only today's pre-deadline predictions can be generated")
    stamp=day.strftime("%Y%m%d")
    stats=batch(programs/stamp,snapshots/stamp,results,cycles,predictions,now,deadlines=deadlines)
    # Never overwrite a previous public feed if any race failed validation.
    if stats["failed"]:
        raise ValueError("Prediction errors: "+json.dumps(stats["failed"],ensure_ascii=False))
    feed=build(predictions,results,day.isoformat())
    assert set(feed)=={"date","source","predictions"}
    for item in feed["predictions"]:
        if set(item)-{"date","venue","race","main","upset","observed_at","features"}:
            raise ValueError("Private fields in public prediction feed")
    public.mkdir(parents=True,exist_ok=True)
    destination=public/(stamp+".json")
    temporary=destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    temporary.replace(destination)
    return dict(**stats,published=len(feed["predictions"]),public_feed=str(destination))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date",type=dt.date.fromisoformat,default=dt.datetime.now(JST).date())
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--snapshots",type=Path,default=Path(".local/exhibition"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--cycles",type=Path,default=Path("config/motor-cycles-reviewed-20261202.json"))
    p.add_argument("--predictions",type=Path,default=Path(".local/ai-predictions"))
    p.add_argument("--public",type=Path,default=Path("data/ai-predictions"))
    p.add_argument("--deadlines",type=Path,default=None,help="Fresh verified official deadlines for this run")
    a=p.parse_args()
    if a.public.resolve()==a.predictions.resolve() or a.public.resolve().is_relative_to(a.predictions.resolve()):
        p.error("Public feed cannot share private prediction storage")
    print(json.dumps(run_pipeline(a.date,a.programs,a.snapshots,a.results,a.cycles,a.predictions,a.public,dt.datetime.now(JST),deadlines=a.deadlines),ensure_ascii=False,indent=2))

if __name__=="__main__":main()
