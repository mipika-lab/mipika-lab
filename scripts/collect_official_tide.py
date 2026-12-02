"""Collect official daily tide extrema, not estimated water levels."""
from urllib.request import Request,urlopen
from parse_official_tide import parse_table
from collect_wakamatsu_tide import fetch_wakamatsu,INDEX
URLS={20:INDEX,14:"https://www.n14.jp/modules/datafile/?page=index_tide_table",19:"https://www.boatrace-shimonoseki.jp/modules/datafile/?page=index_tide_table",24:"https://www.omurakyotei.jp/sio/"}

def fetch_official(day,venue):
    if venue==20:return fetch_wakamatsu(day)
    url=URLS[venue]
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabTide/1.0"}),timeout=20) as res:
        if res.geturl()!=url: raise ValueError("redirect")
        raw=res.read(2000001)
    if len(raw)>2000000: raise ValueError("large response")
    return parse_table(raw.decode("utf-8"),venue,day)

def attach_official(snapshot,loader=fetch_official):
    day=snapshot["date"]
    cache={}
    for r in snapshot["races"]:
        v=r["venue"]
        if v not in URLS: continue
        r.pop("official_tide",None)
        if r["status"]=="cancelled" or not r.get("deadline"): continue
        if v not in cache:
            cache[v]=None
            try: cache[v]=loader(day,v)
            except Exception as e: print("Official tide unavailable",v,type(e).__name__)
        p=cache[v]
        if not p or p.get("date")!=day or p.get("venue")!=v: continue
        at=day+"T"+r["deadline"]+":00+09:00"
        extrema=sorted(p["extrema"],key=lambda e:e["at"])
        trend=None
        if len(extrema)==2 and extrema[0]["at"]<at<extrema[1]["at"]:
            trend="rising" if extrema[0]["kind"]=="low" else "falling"
        r["official_tide"]=dict(p,at=at,trend=trend,source_url=p.get("source_url",URLS[v]),source="racecourse",reference_only=True)
    return snapshot
