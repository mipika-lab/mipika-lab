"""Download official daily K archives on demand; local cache only, no publication."""
import argparse
import datetime as dt
import json
import hashlib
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
    from unpack_lzh import unpack_lzh
    return unpack_lzh(path, day.strftime("K%y%m%d.TXT"))

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--start",type=dt.date.fromisoformat,required=True)
    p.add_argument("--end",type=dt.date.fromisoformat,required=True)
    p.add_argument("--cache",type=Path,default=Path(".local/k-archives"))
    p.add_argument("--output",type=Path,default=Path(".local/results"))
    p.add_argument("--venue",type=int,default=13,help="Venue 1–24; 0 imports all venues")
    p.add_argument("--allow-download",action="store_true",help="Enable only after confirming source usage conditions")
    p.add_argument('--quarantine-incomplete',action='store_true')
    p.add_argument('--parsed-cache',type=Path)
    p.add_argument('--compact-results',action='store_true',help='Write semantically identical compact local result JSON')
    a=p.parse_args(argv)
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    if not 0<=a.venue<=24 or a.start>a.end or a.end>=today:
        p.error("invalid venue or date range (completed dates only)")
    from parse_results import parse
    if a.parsed_cache:
        from parsed_archive_cache import parse_cached
        scripts=Path(__file__).resolve().parent
        version=hashlib.sha256(b''.join((scripts/n).read_bytes() for n in ('parse_results.py','unpack_lzh.py','parsed_archive_cache.py','collect_results.py'))).hexdigest()
    report=[]
    day=a.start
    while day<=a.end:
        try:
            path=a.cache/day.strftime("k%y%m%d.lzh")
            if not path.exists():
                if not a.allow_download:
                    raise ValueError("archive not cached; download not enabled")
                path=acquire(day,a.cache)
            if a.parsed_cache:
                records,rejected,hit=parse_cached(path,day,a.quarantine_incomplete,a.parsed_cache,version,parse,unpack)
                print('PARSED_ARCHIVE_CACHE',day,'hit' if hit else 'miss',flush=True)
            else:
                rejected=[]
                records=parse(unpack(path,day),day.isoformat(),rejected if a.quarantine_incomplete else None)
            if rejected:
                atomic(a.output.parent/'quarantine'/f'{day.isoformat()}.json',json.dumps(rejected,ensure_ascii=False).encode())
                print('QUARANTINE',json.dumps(rejected,ensure_ascii=False),flush=True)
            selected=[(v,r,d) for (v,r),d in records.items() if a.venue==0 or v==a.venue]
            for v,r,d in selected:
                atomic(a.output/day.strftime("%Y%m%d")/f"{v:02}-{r:02}.json",(json.dumps(d,ensure_ascii=False,separators=(",",":") if a.compact_results else None,indent=None if a.compact_results else 2)+"\n").encode())
            report.append(dict(date=day.isoformat(),status="parsed" if selected else "venue_not_present",races=len(selected),venue_counts={str(v):sum(x[0]==v for x in selected) for v in range(1,25)}))
        except Exception as e:
            report.append(dict(date=day.isoformat(),status="failed",error=str(e)))
        day+=dt.timedelta(days=1)
    atomic(a.output/f"collection-{a.venue:02}-{a.start}-{a.end}.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())
    print(json.dumps(report,ensure_ascii=False))
    if any(x["status"]=="failed" for x in report):
        raise SystemExit(1)

if __name__=="__main__":
    main()
