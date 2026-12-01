"""Build cumulative qualification totals from reviewed official result snapshots.
Normal six-finisher races only. Exceptional results require independent review.
No network, scheduling or publication.
"""
from datetime import date,timedelta

def expected_totals(*,meeting_id,venue,day,start,roster,races,reviewed_schedule):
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
        if len(entries)!=6 or sorted(e["lane"] for e in entries)!=list(range(1,7)) or any(type(e.get("finish")) is not int or e.get("start_status")!="normal" for e in entries) or sorted(e["finish"] for e in entries)!=list(range(1,7)):
            raise ValueError("exceptional or incomplete result requires review")
        regs=[str(e["registration"]) for e in entries]
        if len(set(regs))!=6 or any(r not in starts for r in regs): raise ValueError("roster mismatch")
        for e,r in zip(entries,regs):
            starts[r]+=1
            points[r]+=table[e["finish"]-1]
        seen.add(key)
    if seen!=set(reviewed_schedule): raise ValueError("missing or extra results")
    # The supplied schedule must independently cover every completed qualifying race.
    # Penalties and adjustments are not inferred here.
    return dict(meeting_id=meeting_id,date=day,result_key=max(seen),cumulative_starts=starts,cumulative_points=points,verified=False)
