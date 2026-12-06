"""Append verified pre-deadline predictions from shared exhibition snapshots."""
import datetime as dt
import json
from pathlib import Path
from run_live_ai_prediction import run
from publish_ai_predictions import build
from create_ai_prediction import JST

def main():
    now=dt.datetime.now(JST)
    day=now.date().isoformat()
    key=now.strftime("%Y%m%d")
    deadlines=json.loads(Path(f"data/deadlines/{key}.json").read_text())
    checked=dt.datetime.fromisoformat(deadlines["collected_at"])
    if deadlines["date"]!=day or not 0<=(now-checked).total_seconds()<=300:
        raise ValueError("Stale deadline data")
    public=Path(f"data/ai-predictions/{key}.json")
    old=json.loads(public.read_text()) if public.exists() else {"date":day,"predictions":[]}
    if old["date"]!=day: raise ValueError("Feed date mismatch")
    items={(x["venue"],x["race"]):x for x in old["predictions"]}
    private=Path(".local/ai-predictions")
    results=Path(".local/results")
    snapshots=sorted(Path(f"data/exhibition/{key}").glob("??-??.json"))
    counts={"snapshots":len(snapshots),"existing":len(items),"generated":0,"past_deadline":0,"unverified":0,"errors":0,"stale_stop":0}
    for snapshot in snapshots:
        v,n=map(int,snapshot.stem.split("-"))
        if (v,n) in items: continue
        info=deadlines["venues"].get(str(v),{})
        if info.get("status")!="parsed" or info.get("cancellation_check_error") or n in info.get("cancelled_races",[]):
            counts["unverified"]+=1
            continue
        deadline=info.get("races",{}).get(str(n))
        if not deadline:
            counts["unverified"]+=1
            continue
        try:
            now=dt.datetime.now(JST)
            if now.date().isoformat()!=day or (now-checked).total_seconds()>300:
                counts["stale_stop"]+=1
                break
            if now>=dt.datetime.combine(now.date(),dt.time.fromisoformat(deadline),JST):
                counts["past_deadline"]+=1
                continue
            if not (private/key/snapshot.name).exists():
                run(Path(f"data/programs/{key}")/snapshot.name,snapshot,results,Path("config/motor-cycles-reviewed-20261202.json"),private,now,verified_deadline=deadline)
                counts["generated"]+=1
        except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:
            counts["errors"]+=1
            print("AI skipped",snapshot.name,str(exc))
    feed=build(private,results,day)
    for item in feed["predictions"]:
        items.setdefault((item["venue"],item["race"]),item)
    feed["predictions"]=[items[k] for k in sorted(items)]
    print("AI generation summary:",json.dumps(dict(counts,total=len(items))))
    if not items: return
    public.parent.mkdir(parents=True,exist_ok=True)
    tmp=public.with_suffix(".tmp")
    tmp.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(public)

if __name__=="__main__": main()
