"""Collect race-specific official weather and reviewed JMA reference tides."""
import datetime as dt
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from extract_water_weather_v2 import parse_weather
from collect_exhibition import verify_race_identity
from collect_venue_tide_v2 import attach_tides
from collect_official_tide import attach_official
JST=dt.timezone(dt.timedelta(hours=9))

def collect(row,day):
    if row["status"]=="cancelled":return row
    v,n=row["venue"],row["race"]
    url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    try:
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabWeather/1.0"}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError("redirect")
            html=res.read(2000001)
        if len(html)>2000000:raise ValueError("large response")
        verify_race_identity(html,dict(date=day,venue=v,race=n))
        w=parse_weather(html.decode("utf-8"))
        if w and 1<=w["observation_race"]<=n:
            row["water_weather"]=dict(w,date=day,venue=v,requested_race=n,collected_at=dt.datetime.now(JST).isoformat())
    except Exception as e:print(v,n,type(e).__name__,flush=True)
    finally:time.sleep(1)
    return row

def main():
    day=dt.datetime.now(JST).date().isoformat()
    key=day.replace("-","")
    d=json.loads(Path(f"data/deadlines/{key}.json").read_text())
    assert d["date"]==day
    rows=[]
    for k,v in d["venues"].items():
        if v.get("status")!="parsed" or v.get("cancellation_check_error"):continue
        for n in range(1,13):
            deadline=v.get("races",{}).get(str(n))
            cancelled=n in v.get("cancelled_races",[])
            if cancelled or deadline:rows.append(dict(venue=int(k),race=n,deadline=deadline,status="cancelled" if cancelled else "scheduled"))
    assert rows
    # Only query the nearest upcoming race per active venue; preserve prior verified observations.
    now=dt.datetime.now(JST)
    dest=Path(f"data/race-conditions/{key}.json")
    old=json.loads(dest.read_text()) if dest.exists() else {}
    prev={(r["venue"],r["race"]):r for r in old.get("races",[]) if old.get("date")==day}
    selected={}
    for r in rows:
        if r["status"]=="cancelled":continue
        if r["deadline"] and dt.datetime.fromisoformat(day+"T"+r["deadline"]+":00+09:00")>=now:
            selected.setdefault(r["venue"],r)
        w=prev.get((r["venue"],r["race"]),{}).get("water_weather")
        if w:r["water_weather"]=w
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda r:collect(r,day),selected.values()))
    out=attach_tides(dict(schema_version=1,date=day,races=rows))
    out=attach_official(out)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    print("weather",sum("water_weather" in r for r in rows),"tide",sum("tide_context" in r for r in rows))
if __name__=="__main__":main()
