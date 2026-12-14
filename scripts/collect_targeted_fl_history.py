"""Read official completed-date K archives for positive incident candidates.
Never infer absence, rest service, or an incident-to-period link.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from collect_results import acquire,unpack,atomic
from parse_results import parse

JST=dt.timezone(dt.timedelta(hours=9))
def candidates(records, registrations):
    rows={}
    for (v,n),r in records.items():
        day=r["date"]
        if (r["venue"],r["race"])!=(v,n):raise ValueError("race identity mismatch")
        if sorted(x["lane"] for x in r["entries"])!=list(range(1,7)):continue
        for e in r["entries"]:
            reg=str(e["registration"])
            if reg not in registrations:continue
            kind=e.get("start_status")
            if kind=="F" and e.get("finish_status")!="F":continue
            if kind!="F" and not (kind=="L" and e.get("finish_status")=="L0"):continue
            ident=f"{day}/{v:02}/{n:02}/{reg}/{kind}"
            rows[ident]=dict(id=ident,registration=reg,date=day,venue=v,race=n,lane=e["lane"],kind=kind,
                source_url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace('-','')}&jcd={v:02}&rno={n}",
                rest_status="unknown")
    return rows

def registrations_from_reports(folder):
    regs=set()
    k=json.loads((folder/"karatsu.json").read_text())
    if k.get("source_url")!="https://www.boatrace-karatsu.jp/sp/index.php?page=raceinfo-marutoku":raise ValueError("Karatsu source mismatch")
    docs=[k]+[r for r in json.loads((folder/"pdf-report.json").read_text()) if r.get("status")=="collected"]
    for doc in docs:
        for row in doc["rows"]:
            reg=row["registration"]
            if not re.fullmatch(r"\d{4}",reg):raise ValueError("bad registration")
            regs.add(reg)
    if not regs:raise ValueError("no positive period evidence")
    return regs

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",type=dt.date.fromisoformat,required=True)
    p.add_argument("--end",type=dt.date.fromisoformat,required=True)
    p.add_argument("--periods",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--cache",type=Path,default=Path(".local/k-archives"))
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--dates",nargs="+",type=dt.date.fromisoformat,help="Retry only selected completed dates within the range")
    a=p.parse_args()
    today=dt.datetime.now(JST).date()
    if not a.start<=a.end<today or (not a.dates and (a.end-a.start).days>=31) or (a.dates and len(set(a.dates))>31):p.error("completed dates only; maximum 31 per run")
    selected=set(a.dates or [])
    if any(not a.start<=d<=a.end for d in selected):p.error("selected date outside range")
    regs=registrations_from_reports(a.periods)
    rows={}; coverage=[]
    day=a.start
    while day<=a.end:
        if selected and day not in selected:
            day+=dt.timedelta(days=1)
            continue
        try:
            path=a.cache/day.strftime("k%y%m%d.lzh")
            if not path.exists():
                if not a.allow_download:raise ValueError("download not approved")
                path=acquire(day,a.cache)
            rejected=[]
            records=parse(unpack(path,day),day.isoformat(),rejected)
            found=candidates(records,regs)
            rows.update(found)
            coverage.append(dict(date=day.isoformat(),status="partial" if rejected else "parsed",races=len(records),rejected=len(rejected),rejected_races=rejected,
                archive_url="https://www1.mbrace.or.jp/od2/K/"+day.strftime("%Y%m")+"/"+path.name,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),matches=len(found)))
        except Exception as exc:
            coverage.append(dict(date=day.isoformat(),status="failed",error=str(exc)[:200]))
        print(coverage[-1],flush=True)
        day+=dt.timedelta(days=1)
    atomic(a.output,(json.dumps(dict(registrations=sorted(regs),coverage=coverage,incidents=rows,complete=False,period_links_verified=False),ensure_ascii=False,indent=2)+"\n").encode())
    print("Targeted positive incidents:",len(rows),flush=True)
    if any(x["status"]=="failed" for x in coverage):raise SystemExit(1)

if __name__=="__main__":main()
