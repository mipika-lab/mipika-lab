"""Compare complete daily programs within a meeting.
A newly appearing racer is a candidate, not proof of additional assignment.
"""
import argparse
import json
from pathlib import Path
from datetime import date,timedelta

def roster(root, day, venue):
    cards=[json.loads(p.read_text()) for p in sorted((root/day.strftime("%Y%m%d")).glob(f"{venue:02}-??.json"))]
    if len(cards)!=12 or {c.get("race") for c in cards}!=set(range(1,13)):
        return None
    labels={(c.get("meeting_title"),c.get("meeting_day")) for c in cards}
    if len(labels)!=1 or any(c.get("date")!=day.isoformat() or c.get("venue")!=venue or sorted(e["lane"] for e in c["entries"])!=list(range(1,7)) for c in cards):
        return None
    title,number=next(iter(labels))
    if not title or type(number) is not int or not 1<=number<=15:return None
    return title,number,{int(e["registration"]) for c in cards for e in c["entries"]}

def detect(root,day,venue):
    current=roster(root,day,venue)
    if current is None:return None
    title,n,ids=current
    previous=set()
    for offset in range(1,n):
        old=roster(root,day-timedelta(days=offset),venue)
        if old is None or old[:2]!=(title,n-offset):return None
        previous.update(old[2])
    prior=roster(root,day-timedelta(days=1),venue) if n>1 else None
    return dict(venue=venue,date=day.isoformat(),meeting_title=title,meeting_day=n,
                newly_seen=sorted(ids-previous) if n>1 else [],
                absent_today=sorted(prior[2]-ids) if prior else [],
                status="candidate_only",confirmed_additions=[])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date")
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--output",type=Path,default=Path(".local/qualification-probes"))
    a=p.parse_args()
    day=date.fromisoformat(a.date)
    rows=[r for v in range(1,25) if (r:=detect(a.programs,day,v)) is not None]
    dest=a.output/day.strftime("%Y%m%d")/"roster-changes.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    for r in rows:print("ROSTER_CHANGE",json.dumps(r,ensure_ascii=False))
if __name__=="__main__":main()
