"""Resume bounded historical exhibition backfill, never label post-race data pre-race."""
import argparse
import datetime as dt
import json
import math
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from collect_exhibition import verify_race_identity,parse,parse_start_order,JST
from build_analysis import read_races

def fetch(url):
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabExhibitionResearch/1.0"}),timeout=20) as r:
        if r.geturl()!=url: raise ValueError("redirect")
        raw=r.read(2000001)
        if len(raw)>2000000: raise ValueError("oversized page")
        return raw

def extract(html,race):
    verify_race_identity(html,race)
    entries=parse(html,race)
    start=parse_start_order(html)
    if start.get("status")!="order_only" or set(start.get("st_by_lane",{}))!={str(i) for i in range(1,7)}:
        raise ValueError("Incomplete exhibition start data")
    rows=[]
    for e in entries:
        old=next(x for x in race["entries"] if x["lane"]==e["lane"])
        historical=old.get("exhibition_time")
        if type(historical) in (int,float) and historical>0 and abs(historical-e["exhibition_time"])>0.005:
            raise ValueError("Exhibition time conflicts with official result")
        rows.append(dict(e,exhibition_course=start["order"].index(e["lane"])+1,exhibition_st_raw=start["st_by_lane"][str(e["lane"])]))
    return rows

def collect(race,output):
    day,v,n=race["date"],race["venue"],race["race"]
    url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    dest=output/day.replace("-","")/f"{v:02}-{n:02}.json"
    if dest.exists():return "cached"
    try:
        rows=extract(fetch(url),race)
        d=dict(schema_version=1,date=day,venue=v,race=n,source="official_historical_exhibition",source_url=url,collected_at=dt.datetime.now(JST).isoformat(),entries=rows)
        if v==13:
            try:
                from collect_original_exhibition_preview_v2 import collect as original
                d["original_exhibition_candidate"]=original(day,n)
            except Exception:pass
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(d,ensure_ascii=False)+"\n")
        tmp.replace(dest)
        return "saved"
    except Exception as exc:
        print("HISTORICAL_EXHIBITION_ERROR",day,v,n,type(exc).__name__,str(exc),flush=True)
        return "failed"
    finally:time.sleep(2)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path(".local/results"))
    p.add_argument("--output",type=Path,default=Path(".local/historical-exhibition"))
    p.add_argument("--limit",type=int,default=48)
    p.add_argument("--days",type=int,default=365)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if not a.allow_download:p.error("Official source permission required")
    if not 1<=a.limit<=288 or not 1<=a.days<=365:p.error("Invalid batch size or horizon")
    today=dt.datetime.now(JST).date()
    targets=[r for day,r in read_races(a.root) if today-dt.timedelta(days=a.days)<=day<today and not (a.output/day.strftime("%Y%m%d")/f'{r["venue"]:02}-{r["race"]:02}.json').exists()]
    targets.sort(key=lambda r:(r["date"],r["venue"],r["race"]),reverse=True)
    batch=targets[:a.limit]
    with ThreadPoolExecutor(max_workers=2) as pool:statuses=list(pool.map(lambda r:collect(r,a.output),batch))
    print("HISTORICAL_EXHIBITION_BATCH",json.dumps(dict(pending_before=len(targets),attempted=len(batch),saved=statuses.count("saved"),failed=statuses.count("failed"))),flush=True)
    if batch and not statuses.count("saved"):raise SystemExit("No successful downloads; inspect source")
if __name__=="__main__":main()
