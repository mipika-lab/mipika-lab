"""Reconcile positive official FL period observations with historical candidates.
Candidate association is not an official incident-to-rest link.
"""
import argparse
import datetime as dt
import json
from pathlib import Path

def reconcile(periods,histories):
    incidents={}; days={}; expected=set()
    for d in periods:
        expected.update(str(r["registration"]) for r in d["rows"])
    for h in histories:
        if set(h["registrations"])!=expected:raise ValueError("target roster mismatch")
        for c in h["coverage"]:
            day=c["date"];dt.date.fromisoformat(day)
            if day in days:raise ValueError("duplicate coverage date")
            days[day]=c
        for key,r in h["incidents"].items():
            if key in incidents or r["id"]!=key or r["registration"] not in expected or r["kind"] not in ("F","L"):raise ValueError("invalid incident")
            expected_url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?hd={r['date'].replace('-','')}&jcd={r['venue']:02}&rno={r['race']}"
            if r["source_url"]!=expected_url:raise ValueError("unverified result source")
            incidents[key]=r
    rows=[]
    for d in periods:
        observed=dt.datetime.fromisoformat(d["observed_at"]).date()
        for p in d["rows"]:
            reg=p["registration"]
            matches=[r for r in incidents.values() if r["registration"]==reg and dt.date.fromisoformat(r["date"])<=observed]
            rows.append(dict(registration=reg,period_source=d["source_url"],period_basis=d["basis"],observed_at=d["observed_at"],days=p["days"],candidate_incidents=matches,
                status="single_candidate" if len(matches)==1 else "multiple_candidates" if matches else "no_candidate",official_link_verified=False,pending={"F":None,"L":None}))
    return dict(rows=rows,coverage_days=len(days),incomplete_days=[c for c in days.values() if c["status"]!="parsed"],complete=False)

def merge_repair(histories,repair):
    """Replace only previously partial dates, with identical archive fingerprints."""
    days={}; incidents={}; roster=None
    for h in histories:
        regs=sorted(h["registrations"])
        if roster is None:roster=regs
        if regs!=roster:raise ValueError("target roster mismatch")
        for c in h["coverage"]:
            if c["date"] in days:raise ValueError("duplicate original date")
            days[c["date"]]=c
        for k,r in h["incidents"].items():
            if k in incidents:raise ValueError("duplicate original incident")
            incidents[k]=r
    if sorted(repair["registrations"])!=roster:raise ValueError("repair roster mismatch")
    fixed=set()
    for c in repair["coverage"]:
        day=c["date"];old=days.get(day)
        if day in fixed or not old or old["status"]!="partial":raise ValueError("unexpected repair date")
        if c["status"]!="parsed" or c["rejected"]!=0:raise ValueError("repair incomplete")
        if not old.get("sha256") or any(c.get(k)!=old.get(k) for k in ("sha256","archive_url")):raise ValueError("archive fingerprint mismatch")
        if c["races"]!=old["races"]+old["rejected"]:raise ValueError("race count mismatch")
        days[day]=c;fixed.add(day)
    if any(c["status"]!="parsed" for c in days.values()):raise ValueError("unrepaired coverage")
    original_fixed={k:r for k,r in incidents.items() if r["date"] in fixed}
    replacement=repair["incidents"]
    if any(r["date"] not in fixed for r in replacement.values()):raise ValueError("repair incident outside repaired dates")
    if any(replacement.get(k)!=r for k,r in original_fixed.items()):raise ValueError("previous positive incident lost or changed")
    incidents={k:r for k,r in incidents.items() if r["date"] not in fixed}
    if set(incidents)&set(replacement):raise ValueError("duplicate repaired incident")
    incidents.update(replacement)
    return dict(registrations=roster,coverage=[days[d] for d in sorted(days)],incidents=incidents,complete=False,period_links_verified=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--periods",type=Path,required=True)
    p.add_argument("--histories",type=Path,nargs="+",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repair",type=Path)
    p.add_argument("--merged-history",type=Path)
    a=p.parse_args()
    periods=[json.loads((a.periods/"karatsu.json").read_text())]+[r for r in json.loads((a.periods/"pdf-report.json").read_text()) if r["status"]=="collected"]
    histories=[json.loads(p.read_text()) for p in a.histories]
    if a.repair:
        merged=merge_repair(histories,json.loads(a.repair.read_text()))
        histories=[merged]
        if a.merged_history:
            a.merged_history.parent.mkdir(parents=True,exist_ok=True)
            a.merged_history.write_text(json.dumps(merged,ensure_ascii=False,indent=2)+"\n")
    result=reconcile(periods,histories)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print("Candidate rows:",len(result["rows"]),"Coverage days:",result["coverage_days"],"Incomplete days:",len(result["incomplete_days"]))
if __name__=="__main__":main()
