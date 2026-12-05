"""Build staged outputs without modifying production feeds."""
import argparse
import json
from pathlib import Path
from meeting_start_summary import summarize
from judge_ai_prediction import judge

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date")
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--live-results",type=Path,default=Path(".local/live-results"))
    p.add_argument("--programs",type=Path,default=Path(".local/programs"))
    p.add_argument("--predictions",type=Path,default=Path("data/ai-predictions"))
    p.add_argument("--output",type=Path,default=Path(".local/shared-result-outputs"))
    p.add_argument("--public-preview",type=Path,help="Stage only public outputs in a separate preview tree")
    a=p.parse_args()
    key=a.date.replace("-","")
    records=[json.loads(f.read_text()) for f in a.results.glob("*/??-??.json")]
    index={(r["date"],r["venue"],r["race"]):r for r in records}
    for f in a.live_results.glob("*/??-??.json"):
        r=json.loads(f.read_text())
        index.setdefault((r["date"],r["venue"],r["race"]),r)
    records=list(index.values())
    print("Combined result records:",len(records))
    meetings={}
    for f in sorted((a.programs/key).glob("??-??.json")):
        r=json.loads(f.read_text())
        if r.get("meeting_title") and r.get("meeting_day"):
            v=r["venue"]
            meetings[str(v)]={"date":a.date,"venue":v,"meeting_day":r["meeting_day"],"meeting_title":r["meeting_title"],"racers":summarize(records,v,a.date,r["meeting_day"],r["meeting_title"])}
    public=[]
    private=[]
    feed=a.predictions/(key+".json")
    if feed.exists():
        for pred in json.loads(feed.read_text())["predictions"]:
            r=index.get((pred["date"],pred["venue"],pred["race"]))
            if r is None: continue
            verdict=judge(pred,r)
            if verdict["status"]!="confirmed": continue
            identity={k:pred[k] for k in ("date","venue","race")}
            public.append(dict(identity,combination=verdict["combination"]))
            private.append(dict(identity,**verdict))
    dest=a.output/key
    dest.mkdir(parents=True,exist_ok=True)
    for name,value in (("meeting-start",meetings),("official-results",public),("admin-judgments",private)):
        tmp=dest/(name+".tmp")
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2))
        tmp.replace(dest/(name+".json"))
    if a.public_preview:
        target=a.public_preview/"data"/"shared-result-outputs"/key
        target.mkdir(parents=True,exist_ok=True)
        for name,value in (("meeting-start",meetings),("official-results",public)):
            tmp=target/(name+".tmp")
            tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
            tmp.replace(target/(name+".json"))
    print("Meeting summaries:",len(meetings),"AI judgments:",len(private))

if __name__=="__main__":
    main()
