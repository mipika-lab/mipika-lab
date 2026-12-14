"""Stage live results without replacing official archive records."""
import argparse
import json
import datetime as dt
import time
from pathlib import Path
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
from live_result_parser import parse

def collect(path, output):
    p=json.loads(path.read_text())
    day,v,n=p["date"],p["venue"],p["race"]
    dest=output/day.replace("-","")/path.name
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    if dest.exists():
        try:
            cached=json.loads(dest.read_text())
            roster={e["lane"]:str(e["registration"]) for e in cached["entries"]}
            expected={e["lane"]:str(e["registration"]) for e in p["entries"]}
            if ((cached["date"],cached["venue"],cached["race"])==(day,v,n)
                and len(cached["entries"])==6 and roster==expected
                and cached["source_url"]==url and cached["trifecta"]["status"]=="established"):

                return "existing"
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            pass
        # Invalid local cache must not enter the result aggregation.
        dest.unlink(missing_ok=True)
    try:
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabResearch/1.0"}),timeout=20) as res:
            if res.geturl()!=url: raise ValueError("Redirect")
            result=parse(res.read().decode("utf-8"),p)
        result["source_url"]=url
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(result,ensure_ascii=False))
        tmp.replace(dest)
        return "collected"
    except Exception as exc:
        print(path.name, type(exc).__name__,str(exc),flush=True)
        return "unconfirmed"

def main():
    a=argparse.ArgumentParser()
    a.add_argument("date")
    a.add_argument("--programs",type=Path,default=Path(".local/programs"))
    a.add_argument("--output",type=Path,default=Path(".local/live-results"))
    a.add_argument("--limit",type=int,default=0)
    a.add_argument("--budget",type=float,default=None,help="Stop starting new batches after this many seconds; finish in-flight work")
    a.add_argument("--due-only",action="store_true")
    a.add_argument("--defer-unconfirmed",action="store_true",help="Retry on the next scheduled cycle instead of immediately")
    a.add_argument("--cycle-snapshot",action="store_true",help="Use same-cycle schedule only for races already due at snapshot time")
    p=a.parse_args()
    if p.budget is not None and (p.budget<=0 or not p.defer_unconfirmed): a.error("--budget requires a positive duration and --defer-unconfirmed")
    dt.date.fromisoformat(p.date)
    paths=sorted((p.programs/p.date.replace("-","")).glob("??-??.json"))
    if not paths: raise SystemExit("No programs")
    if p.due_only:
        now=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
        feed=json.loads((Path("data/deadlines")/(p.date.replace("-","")+".json")).read_text())
        age=(now-dt.datetime.fromisoformat(feed["collected_at"])).total_seconds()
        if feed["date"]!=p.date or not 0<=age<=(900 if p.cycle_snapshot else 300):
            raise SystemExit("Missing fresh deadline schedule")
        # An older schedule is only a candidate filter; never infer a result from it.
        # The strict official result parser still verifies identity, roster and payout.
        reference=min(now,dt.datetime.fromisoformat(feed["collected_at"])) if p.cycle_snapshot and age>300 else now
        due=[]
        for path in paths:
            card=json.loads(path.read_text())
            venue=feed["venues"].get(str(card["venue"]),{})
            stamp=venue.get("races",{}).get(str(card["race"]))
            if venue.get("status")!="parsed" or not stamp or card["race"] in venue.get("cancelled_races",[]): continue
            cutoff=dt.datetime.combine(dt.date.fromisoformat(p.date),dt.time.fromisoformat(stamp),now.tzinfo)
            if reference>=cutoff+dt.timedelta(minutes=5): due.append(path)
        print("Due result candidates:",len(due),"of",len(paths))
        paths=due
        if not paths:
            print("No results due yet")
            return
    if p.limit: paths=paths[:p.limit]
    started=time.monotonic()
    states=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for offset in range(0,len(paths),2):
            if p.budget is not None and time.monotonic()-started>=p.budget:
                print("Live result budget reached; resume next cycle",flush=True)
                break
            states.extend(pool.map(lambda path:collect(path,p.output),paths[offset:offset+2]))
    if len(states)<len(paths):
        print("Live result deferred:",len(paths)-len(states),flush=True)
    if p.due_only and not p.defer_unconfirmed:
        pending=[path for path,state in zip(paths,states) if state=="unconfirmed"]
        if pending:
            print("Retrying unconfirmed results:",len(pending),flush=True)
            with ThreadPoolExecutor(max_workers=2) as pool:
                retried=iter(pool.map(lambda path:collect(path,p.output),pending))
                states=[next(retried) if state=="unconfirmed" else state for state in states]
    print("Live result coverage:",{s:states.count(s) for s in sorted(set(states))})
    if not any(s in ("collected","existing") for s in states): raise SystemExit("No confirmed live results")

if __name__=="__main__": main()
