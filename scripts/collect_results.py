"""Download official daily K archives on demand; local cache only, no publication."""
import argparse
import datetime as dt
import json
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)

def acquire(day, cache):
    name=day.strftime("k%y%m%d.lzh")
    path=cache/name
    if not path.exists():
        url="https://www1.mbrace.or.jp/od2/K/"+day.strftime("%Y%m")+"/"+name
        with urlopen(Request(url,headers={"User-Agent":"MipikaLab research/1.0"}),timeout=30) as response:
            raw=response.read(5_000_001)
        if len(raw)>5_000_000 or len(raw)<22 or raw[2:5]!=b"-lh":
            raise ValueError("invalid LZH response")
        atomic(path,raw)
        time.sleep(2)
    return path

def unpack(path, day):
    # lha must be installed; extract only the expected member to stdout.
    member=day.strftime("K%y%m%d.TXT")
    proc=subprocess.run(["lha","pq",str(path.resolve()),member],capture_output=True,timeout=30,check=True)
    if not proc.stdout or len(proc.stdout)>10_000_000:
        raise ValueError("empty or oversized extracted text")
    return proc.stdout

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",type=dt.date.fromisoformat,required=True)
    p.add_argument("--end",type=dt.date.fromisoformat,required=True)
    p.add_argument("--cache",type=Path,default=Path(".local/k-archives"))
    p.add_argument("--output",type=Path,default=Path(".local/results"))
    p.add_argument("--venue",type=int,default=13)
    p.add_argument("--allow-download",action="store_true",help="Enable only after confirming source usage conditions")
    a=p.parse_args()
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    if not 1<=a.venue<=24 or a.start>a.end or a.end>=today:
        p.error("invalid venue or date range (completed dates only)")
    from parse_results import parse
    report=[]
    day=a.start
    while day<=a.end:
        try:
            path=a.cache/day.strftime("k%y%m%d.lzh")
            if not path.exists():
                if not a.allow_download:
                    raise ValueError("archive not cached; download not enabled")
                path=acquire(day,a.cache)
            records=parse(unpack(path,day),day.isoformat())
            selected=[(v,r,d) for (v,r),d in records.items() if v==a.venue]
            for v,r,d in selected:
                atomic(a.output/day.strftime("%Y%m%d")/f"{v:02}-{r:02}.json",(json.dumps(d,ensure_ascii=False,indent=2)+"\n").encode())
            report.append(dict(date=day.isoformat(),status="parsed" if selected else "venue_not_present",races=len(selected)))
        except Exception as e:
            report.append(dict(date=day.isoformat(),status="failed",error=str(e)))
        day+=dt.timedelta(days=1)
    atomic(a.output/f"collection-{a.venue:02}-{a.start}-{a.end}.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())
    print(json.dumps(report,ensure_ascii=False))
    if any(x["status"]=="failed" for x in report):
        raise SystemExit(1)

if __name__=="__main__":
    main()
