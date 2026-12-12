"""Append verified pre-deadline predictions from shared exhibition snapshots."""
import datetime as dt
import json
import subprocess
from pathlib import Path
from run_live_ai_prediction import run, prepare_history
from publish_ai_predictions import build
from create_ai_prediction import JST

def main():
    now=dt.datetime.now(JST)
    day=now.date().isoformat()
    key=now.strftime("%Y%m%d")
    def load_deadlines():
        data=json.loads(Path(f"data/deadlines/{key}.json").read_text())
        stamp=dt.datetime.fromisoformat(data["collected_at"])
        return data,stamp
    deadlines,checked=load_deadlines()
    if deadlines["date"]!=day or not 0<=(now-checked).total_seconds()<=300:
        subprocess.run(["python","scripts/collect_deadlines.py","--date",day,"--max-age-seconds","60"],check=True,timeout=60)
        deadlines,checked=load_deadlines()
        now=dt.datetime.now(JST)
        if deadlines["date"]!=day or not 0<=(now-checked).total_seconds()<=300:
            raise ValueError("Stale deadline data after refresh")
    public=Path(f"data/ai-predictions/{key}.json")
    old=json.loads(public.read_text()) if public.exists() else {"date":day,"predictions":[]}
    if old["date"]!=day: raise ValueError("Feed date mismatch")
    items={(x["venue"],x["race"]):x for x in old["predictions"]}
    private=Path(".local/ai-predictions")
    results=Path(".local/results")
    def flush_feed():
        # Public picks are immutable; recover verified private predictions from earlier attempts.
        feed=build(private,results,day)
        for item in feed["predictions"]:
            items.setdefault((item["venue"],item["race"]),item)
        feed["predictions"]=[items[k] for k in sorted(items)]
        if not items: return
        content=json.dumps(feed,ensure_ascii=False,indent=2)+"\n"
        if public.exists() and public.read_text()==content: return
        public.parent.mkdir(parents=True,exist_ok=True)
        tmp=public.with_suffix(".tmp")
        tmp.write_text(content)
        tmp.replace(public)
    flush_feed()
    def deadline_order(snapshot):
        v,n=map(int,snapshot.stem.split("-"))
        return deadlines["venues"].get(str(v),{}).get("races",{}).get(str(n)) or "99:99",snapshot.name
    snapshots=sorted(Path(f"data/exhibition/{key}").glob("??-??.json"),key=deadline_order)
    counts={"snapshots":len(snapshots),"existing":len(items),"generated":0,"past_deadline":0,"unverified":0,"errors":0,"stale_stop":0}
    history_context=None
    cycles=Path('config/motor-cycles-reviewed-20261202.json')
    for snapshot in snapshots:
        v,n=map(int,snapshot.stem.split("-"))
        if (v,n) in items: continue
        info=deadlines["venues"].get(str(v),{})
        if info.get("status")!="parsed" or info.get("cancellation_check_error") or n in info.get("cancelled_races",[]):
            counts["unverified"]+=1
            print("AI skipped",snapshot.name,"deadline/cancellation unverified",flush=True)
            continue
        deadline=info.get("races",{}).get(str(n))
        if not deadline:
            counts["unverified"]+=1
            continue
        try:
            now=dt.datetime.now(JST)
            if now.date().isoformat()!=day or (now-checked).total_seconds()>300:
                counts["stale_stop"]+=1
                print("AI stopped",snapshot.name,"deadline data stale or date changed",flush=True)
                break
            if now>=dt.datetime.combine(now.date(),dt.time.fromisoformat(deadline),JST):
                counts["past_deadline"]+=1
                print("AI skipped",snapshot.name,"deadline passed",flush=True)
                continue
            if not (private/key/snapshot.name).exists():
                if history_context is None:
                    history_context=prepare_history(now.date(),results,cycles)
                now=dt.datetime.now(JST)
                if now.date().isoformat()!=day or (now-checked).total_seconds()>300:
                    counts["stale_stop"]+=1
                    break
                if now>=dt.datetime.combine(now.date(),dt.time.fromisoformat(deadline),JST):
                    counts["past_deadline"]+=1
                    continue
                created=run(Path(f"data/programs/{key}")/snapshot.name,snapshot,results,cycles,private,now,verified_deadline=deadline,history_context=history_context)
                if dt.datetime.now(JST)>=dt.datetime.combine(now.date(),dt.time.fromisoformat(deadline),JST):
                    created.unlink(missing_ok=True)
                    counts["past_deadline"]+=1
                    print("AI skipped",snapshot.name,"generation completed after deadline",flush=True)
                    continue
                counts["generated"]+=1
                flush_feed()
        except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:
            counts["errors"]+=1
            print("AI skipped",snapshot.name,str(exc))
    flush_feed()
    print("AI generation summary:",json.dumps(dict(counts,total=len(items))))

if __name__=="__main__": main()
