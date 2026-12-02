import argparse
import datetime as dt
import json
import time
from pathlib import Path
from urllib.request import Request,urlopen
from parse_live_deadlines import parse
from collect_results import atomic

def main():
    p=argparse.ArgumentParser()
    p.add_argument("day",type=dt.date.fromisoformat)
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--output",type=Path,default=Path(".local/live-deadlines.json"))
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if not a.allow_download: p.error("download approval required")
    if a.day!=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date(): p.error("today only")
    venues=sorted({int(f.name.split("-")[0]) for f in (a.programs/a.day.strftime("%Y%m%d")).glob("??-??.json")})
    if not venues: raise ValueError("no active venue programs")
    report={}
    for v in venues:
        url=f"https://www.boatrace.jp/owpc/pc/race/racelist?jcd={v:02}&hd={a.day:%Y%m%d}&rno=1"
        try:
            with urlopen(Request(url,headers={"User-Agent":"MipikaLab research/1.0"}),timeout=20) as response:
                raw=response.read(2000001)
            if len(raw)>2000000: raise ValueError("response too large")
            html=raw.decode("utf-8")
            report[str(v)]={"status":"confirmed","deadlines":parse(html),"change_notice":"締切予定時刻が変更" in html}
        except Exception as e:
            report[str(v)]={"status":"unverified","error":str(e)}
        print(v,report[str(v)],flush=True)
        time.sleep(2)
    atomic(a.output,json.dumps({"date":str(a.day),"checked_at":dt.datetime.now(dt.timezone.utc).isoformat(),"venues":report},ensure_ascii=False).encode())
    if not all(x["status"]=="confirmed" for x in report.values()): raise SystemExit(1)

if __name__=="__main__": main()
