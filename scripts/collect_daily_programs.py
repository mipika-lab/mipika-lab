"""Acquire the official daily B archive on explicit opt-in; build local race data."""
import argparse
import datetime as dt
import json
from pathlib import Path
from urllib.request import Request,urlopen
from collect_results import atomic
from unpack_lzh import unpack_lzh
from parse_program import parse
from build_daily_race_data import run

def acquire(day,cache,allow_download=False):
    name=day.strftime("b%y%m%d.lzh")
    path=Path(cache)/name
    if path.exists():
        parse(unpack_lzh(path,day.strftime("B%y%m%d.TXT")),day.isoformat())
        return path
    if not allow_download: raise ValueError("archive not cached; download not enabled")
    url="https://www1.mbrace.or.jp/od2/B/"+day.strftime("%Y%m")+"/"+name
    with urlopen(Request(url,headers={"User-Agent":"MipikaLab research/1.0"}),timeout=30) as response:
        if response.geturl()!=url: raise ValueError("unexpected redirect")
        raw=response.read(5_000_001)
    if not 22<=len(raw)<=5_000_000 or raw[2:5]!=b"-lh": raise ValueError("invalid archive")
    candidate=path.with_suffix(".pending.lzh")
    atomic(candidate,raw)
    try:
        parse(unpack_lzh(candidate,day.strftime("B%y%m%d.TXT")),day.isoformat())
        candidate.replace(path)
    finally:
        candidate.unlink(missing_ok=True)
    return path

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("day",type=dt.date.fromisoformat)
    p.add_argument("--root",type=Path,default=Path(".local"))
    p.add_argument("--motor-cycles",type=Path)
    p.add_argument("--verify-cache",action="store_true")
    p.add_argument("--allow-download",action="store_true",help="Enable only after source usage conditions have been confirmed")
    a=p.parse_args()
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    if a.day>today+dt.timedelta(days=1): p.error("date too far in future")
    source=acquire(a.day,a.root/"b-archives",a.allow_download)
    print(json.dumps(run(source,a.day,a.root,a.motor_cycles,verify_cache=a.verify_cache),ensure_ascii=False,indent=2))
