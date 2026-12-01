"""Build cumulative qualification totals from reviewed official result snapshots.
Exceptional results and penalties require independently reviewed per-entry adjustments.
No network, scheduling or publication.
"""
from datetime import date,timedelta

def expected_totals(*,meeting_id,venue,day,start,roster,races,reviewed_schedule,reviewed_adjustments=None):
    if not meeting_id or type(venue) is not int or not 1<=venue<=24:
        raise ValueError("invalid meeting")
    if not roster or any(type(r) is not int or not 1000<=r<=9999 for r in roster) or len(set(roster))!=len(roster):
        raise ValueError("invalid roster")
    first,last=date.fromisoformat(start),date.fromisoformat(day)
    if not 0<=(last-first).days<=10: raise ValueError("invalid period")
    if not isinstance(reviewed_schedule,dict) or not reviewed_schedule:
        raise ValueError("reviewed race schedule required")
    starts={str(r):0 for r in roster}
    points=starts.copy()
    seen=set()
    adjustments=reviewed_adjustments if reviewed_adjustments is not None else {}
    if not isinstance(adjustments,dict): raise ValueError('invalid adjustments')
    used=set()
    for race in sorted(races,key=lambda r:(r["date"],r["race"])):
        d=date.fromisoformat(race["date"])
        n=race["race"]
        key=f"{d.isoformat()}:{n:02d}"
        if race.get("venue")!=venue or not first<=d<=last or type(n) is not int or not 1<=n<=12 or key in seen or key not in reviewed_schedule:
            raise ValueError("unexpected race")
        table=reviewed_schedule[key]
        if not isinstance(table,list) or len(table)!=6 or any(type(v) is not int or not 0<=v<=99 for v in table):
            raise ValueError("unverified scoring")
        entries=race["entries"]
        if len(entries)!=6 or sorted(e["lane"] for e in entries)!=list(range(1,7)):
            raise ValueError("exceptional or incomplete result requires review")
        regs=[str(e["registration"]) for e in entries]
        if len(set(regs))!=6 or any(r not in starts for r in regs): raise ValueError("roster mismatch")
        normal=all(type(e.get("finish")) is int and e.get("start_status")=="normal" for e in entries) and sorted(e["finish"] for e in entries)==list(range(1,7))
        for e,r in zip(entries,regs):
            adjustment_key=f"{key}:{r}"
            if adjustment_key in adjustments:
                a=adjustments[adjustment_key]
                if not isinstance(a,dict) or a.get("reviewed") is not True or not isinstance(a.get("source"),str) or not a["source"].strip() or type(a.get("starts")) is not int or a["starts"] not in (0,1) or type(a.get("net_points")) is not int or not -99<=a["net_points"]<=99:
                    raise ValueError("invalid reviewed adjustment")
                if a.get("finish_status")!=e.get("finish_status") or a.get("start_status")!=e.get("start_status"):
                    raise ValueError("adjustment result mismatch")
                starts[r]+=a["starts"]
                points[r]+=a["net_points"]
                used.add(adjustment_key)
            elif normal:
                starts[r]+=1
                points[r]+=table[e["finish"]-1]
            else:
                raise ValueError("exceptional race requires review for all entries")
        seen.add(key)
    if seen!=set(reviewed_schedule): raise ValueError("missing or extra results")
    if used!=set(adjustments): raise ValueError('unused adjustment')
    # The supplied schedule must independently cover every completed qualifying race.
    # Penalties and adjustments are not inferred here.
    return dict(meeting_id=meeting_id,date=day,result_key=max(seen),cumulative_starts=starts,cumulative_points=points,verified=False)
