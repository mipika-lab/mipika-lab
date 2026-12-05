"""Stage live results without replacing official archive records."""
import argparse
import json
import datetime as dt
from pathlib import Path
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
from live_result_parser import parse

def collect(path, output):
    p=json.loads(path.read_text())
    day,v,n=p["date"],p["venue"],p["race"]
    dest=output/day.replace("-","")/path.name
    if dest.exists(): return "existing"
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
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
    p=a.parse_args()
    dt.date.fromisoformat(p.date)
    paths=sorted((p.programs/p.date.replace("-","")).glob("??-??.json"))
    if not paths: raise SystemExit("No programs")
    if p.limit: paths=paths[:p.limit]
    with ThreadPoolExecutor(max_workers=2) as pool:
        states=list(pool.map(lambda path:collect(path,p.output),paths))
    print("Live result coverage:",{s:states.count(s) for s in sorted(set(states))})
    if not any(s in ("collected","existing") for s in states): raise SystemExit("No confirmed live results")

if __name__=="__main__": main()
