"""Append verified pre-deadline predictions from shared exhibition snapshots."""
import argparse
import datetime as dt
import time
import json
import subprocess
from pathlib import Path
from run_live_ai_prediction import run, prepare_history
from publish_ai_predictions import build
from create_ai_prediction import JST

def refresh_deadlines(day, load_deadlines, now, refresh_timeout, allow_refresh=True):
    """Fail closed if a verified deadline feed cannot be refreshed within budget."""
    try:
        data,checked=load_deadlines()
        if data["date"]==day and checked.tzinfo is not None and 0<=(now-checked).total_seconds()<=300:
            return data,checked
    except (OSError,ValueError,KeyError,TypeError):
        pass
    if not allow_refresh:
        return None
    try:
        subprocess.run(["python","scripts/collect_deadlines.py","--date",day,"--max-age-seconds","60"],check=True,timeout=refresh_timeout)
        data,checked=load_deadlines()
        now=dt.datetime.now(JST)
        if data["date"]==day and checked.tzinfo is not None and 0<=(now-checked).total_seconds()<=300:
            return data,checked
    except (subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError) as exc:
        print("AI deadline refresh unavailable",str(exc),flush=True)
    return None

def newer_partial_blocks(snapshot, partial):
    """Fail closed when a newer incomplete observation supersedes full exhibition."""
    if not partial.exists():
        return False
    try:
        full=json.loads(snapshot.read_text())
        other=json.loads(partial.read_text())
        if any(full[k]!=other[k] for k in ("date","venue","race")):
            return True
        if other.get("source")!="official_pre_race":
            return True
        if other.get("withdrawal"):
            return True
        return dt.datetime.fromisoformat(other["observed_at"])>=dt.datetime.fromisoformat(full["observed_at"])
    except (OSError,ValueError,KeyError,TypeError):
        return True

def main(refresh_timeout=120, budget=None, allow_refresh=True):
    started=time.monotonic()
    now=dt.datetime.now(JST)
    day=now.date().isoformat()
    key=now.strftime("%Y%m%d")
    def load_deadlines():
        data=json.loads(Path(f"data/deadlines/{key}.json").read_text())
        stamp=dt.datetime.fromisoformat(data["collected_at"])
        return data,stamp
    # No network refresh is needed when every exhibition already has a public pick.
    # Do not bypass verification for any new candidate or private unpublished pick.
    public=Path(f"data/ai-predictions/{key}.json")
    snapshots_dir=Path(f"data/exhibition/{key}")
    try:
        old=json.loads(public.read_text()) if public.exists() else {"date":day,"predictions":[]}
        if old["date"]==day:
            published={(x["venue"],x["race"]) for x in old["predictions"]}
            candidates={tuple(map(int,p.stem.split("-"))) for p in snapshots_dir.glob("??-??.json")}
            private_candidates={tuple(map(int,p.stem.split("-"))) for p in Path(f".local/ai-predictions/{key}").glob("??-??.json")}
            if (candidates | private_candidates)<=published:
                print("AI checkpoint: no unpublished snapshots; deadline refresh unnecessary",flush=True)
                return
    except (OSError,ValueError,KeyError,TypeError):
        pass
    verified=refresh_deadlines(day,load_deadlines,now,refresh_timeout,allow_refresh)
    if verified is None:
        print("AI checkpoint skipped: deadline feed unavailable or stale",flush=True)
        return
    deadlines,checked=verified
    now=dt.datetime.now(JST)
    public=Path(f"data/ai-predictions/{key}.json")
    old=json.loads(public.read_text()) if public.exists() else {"date":day,"predictions":[]}
    if old["date"]!=day: raise ValueError("Feed date mismatch")
    items={(x["venue"],x["race"]):x for x in old["predictions"]}
    private=Path(".local/ai-predictions")
    results=Path(".local/results")
    def flush_feed():
        # Public picks are immutable; recover verified private predictions from earlier attempts.
        feed=build(private,results,day,exclude=set(items),judge_results=False)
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
        if budget is not None and time.monotonic()-started>=budget:
            print("AI checkpoint budget reached; resume next checkpoint",flush=True)
            break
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
            partial=Path(f"data/exhibition-partial/{key}")/snapshot.name
            if newer_partial_blocks(snapshot,partial):
                counts["unverified"]+=1
                print("AI skipped",snapshot.name,"partial or withdrawal evidence",flush=True)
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
                if newer_partial_blocks(snapshot,partial):
                    counts["unverified"]+=1
                    continue
                created=run(Path(f"data/programs/{key}")/snapshot.name,snapshot,results,cycles,private,now,verified_deadline=deadline,history_context=history_context)
                if dt.datetime.now(JST)>=dt.datetime.combine(now.date(),dt.time.fromisoformat(deadline),JST):
                    created.unlink(missing_ok=True)
                    counts["past_deadline"]+=1
                    print("AI skipped",snapshot.name,"generation completed after deadline",flush=True)
                    continue
                if newer_partial_blocks(snapshot,partial):
                    created.unlink(missing_ok=True)
                    counts["unverified"]+=1
                    continue
                counts["generated"]+=1
                flush_feed()
        except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:
            counts["errors"]+=1
            print("AI skipped",snapshot.name,str(exc))
    flush_feed()
    print("AI generation summary:",json.dumps(dict(counts,total=len(items))))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--refresh-timeout",type=float,default=120)
    parser.add_argument("--shared-deadlines-only",action="store_true")
    parser.add_argument("--budget",type=float,default=None)
    args=parser.parse_args()
    if args.refresh_timeout<=0 or (args.budget is not None and not 0<args.refresh_timeout<args.budget):
        parser.error("refresh timeout must be positive and shorter than the checkpoint budget")
    main(args.refresh_timeout,args.budget,not args.shared_deadlines_only)
