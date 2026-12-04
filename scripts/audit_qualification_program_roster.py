"""Diagnostic only: compare current program identities with captured standings.
A matching roster does not establish scoring rules or the standings date.
"""
import argparse
import json
from pathlib import Path

def audit(programs, candidates, day):
    groups={}
    for p in sorted(programs.glob("??-??.json")):
        d=json.loads(p.read_text())
        if d.get("date")!=day:
            continue
        v=d["venue"]
        g=groups.setdefault(v,{"titles":set(),"days":set(),"registrations":set(),"races":set()})
        g["titles"].add(d.get("meeting_title") or "")
        g["days"].add(str(d.get("meeting_day")))
        g["races"].add(d["race"])
        g["registrations"].update(int(e["registration"]) for e in d["entries"])
    out=[]
    for v,g in sorted(groups.items()):
        c=candidates.get(f"{v:02}",{})
        tables=c.get("candidates",[])
        rows=tables[0]["rows"] if len(tables)==1 else []
        ids={r["registration"] for r in rows}
        missing=g["registrations"]-ids
        extra=ids-g["registrations"]
        out.append(dict(venue=v,meeting_titles=sorted(g["titles"]),meeting_days=sorted(g["days"]),program_races=len(g["races"]),program_racers=len(g["registrations"]),candidate_racers=len(ids),missing_from_standings=sorted(missing),extra_in_standings=sorted(extra),candidate_rejections=tables[0]["rejected"] if len(tables)==1 else None,identity_check=("exact_roster" if not extra else "current_roster_covered") if len(g["titles"])==1 and "" not in g["titles"] and len(g["days"])==1 and g["days"]!={"None"} and g["races"]==set(range(1,13)) and rows and len(rows)==len(ids) and not missing and tables[0]["rejected"]==0 else "review_required",publication_ready=False))
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date")
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--probes",type=Path,default=Path(".local/qualification-probes"))
    a=p.parse_args()
    key=a.date.replace("-","")
    folder=a.probes/key
    candidates=json.loads((folder/"parsed-candidates.json").read_text())
    report=audit(a.programs/key,candidates,a.date)
    (folder/"program-roster-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    for row in report:
        print("ROSTER",json.dumps(row,ensure_ascii=False))
if __name__=="__main__": main()
