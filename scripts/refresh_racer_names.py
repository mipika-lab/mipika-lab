"""Fetch official full racer names; keep the latest available official period."""
import argparse
import datetime as dt
import io
import json
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from parse_racers import parse

BASE="https://www.boatrace.jp/static_extra/pc_static/download/data/kibetsu/"
def periods(day):
    year=day.year
    month=10 if day.month>=11 else 4 if day.month>=5 else 10
    if day.month<5:year-=1
    return [f"{year%100:02}{month:02}",f"{(year if month==10 else year-1)%100:02}{4 if month==10 else 10:02}"]

def refresh(day,output):
    import lhafile
    names={}
    loaded=[]
    for period in reversed(periods(day)):
        url=BASE+"fan"+period+".lzh"
        try:
            with urlopen(Request(url,headers={"User-Agent":"MipikaLabAnalysis/1.0"}),timeout=45) as response:
                raw=response.read(20_000_001)
        except HTTPError as e:
            if e.code in (404,410):continue
            raise
        if not raw or len(raw)>20_000_000:raise ValueError("invalid archive size")
        archive=lhafile.Lhafile(io.BytesIO(raw))
        members=[x for x in archive.infolist() if x.filename.lower().endswith(".txt")]
        if len(members)!=1 or not 0<members[0].file_size<=20_000_000:raise ValueError("unexpected archive contents")
        racers=parse(archive.read(members[0].filename),period)["racers"]
        names.update({k:v["name"] for k,v in racers.items() if v["name"]})
        loaded.append(period)
    if len(names)<1000 or names.get("5264")!="登みひ果":raise ValueError("registry validation failed")
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(schema_version=1,periods=loaded,names=names),ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    tmp.replace(output)
    print("Verified racer names:",len(names),loaded)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=Path("data/metadata/racer-names.json"))
    a=p.parse_args()
    refresh(dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date(),a.output)
