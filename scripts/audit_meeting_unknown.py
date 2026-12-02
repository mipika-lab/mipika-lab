"""Export unknown observed meeting classifications for targeted review."""
import datetime as dt
import json
import sys
from pathlib import Path
from collections import defaultdict,Counter
from build_analysis import read_races
from meeting_composition import meeting_compositions

def main():
    as_of=dt.date.fromisoformat(sys.argv[1])
    root=Path(".local")
    roster=json.loads(Path("data/metadata/racer-sex.json").read_text())
    races=[(d,r) for d,r in read_races(root/"results") if as_of-dt.timedelta(days=365)<=d<as_of]
    categories=meeting_compositions(races,roster,as_of)
    days=defaultdict(list)
    for d,r in races:
        days[d,r["venue"]].append(r)
    report=[]
    for (d,v),rows in sorted(days.items()):
        unknown=[r["race"] for r in rows if categories.get((d,v,r["race"]),"unknown")=="unknown"]
        if not unknown: continue
        missing=sorted(set(range(1,13))-{r["race"] for r in rows})
        regs=sorted({str(e["registration"]) for r in rows for e in r["entries"] if e.get("start_status")!="absent" and str(e["registration"]) not in roster})
        report.append(dict(date=str(d),venue=v,unknown_races=unknown,missing_races=missing,unknown_registrations=regs,meeting_titles=sorted({str(r.get("meeting_title")) for r in rows}),meeting_days=sorted({str(r.get("meeting_day")) for r in rows})))
    out=dict(counts=dict(Counter(categories.values())),unknown_days=report)
    dest=root/"reports"/"meeting-unknown.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    print("MEETING_UNKNOWN_AUDIT",json.dumps(out,ensure_ascii=False))
if __name__=="__main__":
    main()
