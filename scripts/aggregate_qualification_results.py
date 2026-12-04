"""Rebuild meeting standings from official result cards; never guess scoring rules.
Input is a reviewed qualification schedule with a full roster and explicit
scoring/incident adjustments. Missing or exceptional races are not fabricated.
"""
from datetime import date
import re

def aggregate(rules, cards, through):
    day=date.fromisoformat(through)
    start=date.fromisoformat(rules["qualification_start"])
    end=date.fromisoformat(rules["qualification_end"])
    venue=rules["venue"]
    if rules.get("reviewed") is not True or not start<=day<=end or type(venue) is not int or not 1<=venue<=24:
        raise ValueError("unverified meeting rules")
    roster=rules["roster"]
    if not isinstance(roster,list) or not roster or any(type(r) is not int or not 1000<=r<=9999 for r in roster) or len(set(roster))!=len(roster):
        raise ValueError("invalid roster")
    rows={r:dict(registration=r,points=0,starts=0,excluded=False) for r in roster}
    schedule=rules["race_scores"]
    reviewed=rules.get("reviewed_adjustments",{})
    seen=set()
    for card in sorted(cards,key=lambda c:(c["date"],c["race"])):
        d=date.fromisoformat(card["date"])
        if card["venue"]!=venue or not start<=d<=day or card.get("meeting_title")!=rules["meeting_title"]:
            raise ValueError("meeting mismatch")
        race=card["race"]
        key=f"{d.isoformat()}/{race:02}"
        if key in seen or key not in schedule:
            raise ValueError("duplicate or unverified race")
        seen.add(key)
        scores=schedule[key]
        if not isinstance(scores,list) or len(scores)!=6 or any(type(p) is not int or not 0<=p<=99 for p in scores):
            raise ValueError("invalid race scoring")
        entries=card["entries"]
        if sorted(e["lane"] for e in entries)!=list(range(1,7)) or len({str(e["registration"]) for e in entries})!=6:
            raise ValueError("incomplete result")
        for e in entries:
            reg=int(e["registration"])
            if reg not in rows: raise ValueError("unknown racer")
            row=rows[reg]
            adj=reviewed.get(key+"/"+str(reg))
            if adj is not None:
                if adj.get("verified") is not True or type(adj.get("points")) is not int or type(adj.get("starts")) is not int or adj["starts"] not in (0,1) or type(adj.get("excluded")) is not bool:
                    raise ValueError("unverified adjustment")
                row["points"]+=adj["points"]; row["starts"]+=adj["starts"]; row["excluded"]|=adj["excluded"]
            else:
                finish=e.get("finish")
                if type(finish) is not int or not 1<=finish<=6 or e.get("start_status")!="normal":
                    raise ValueError("incident requires reviewed scoring")
                row["points"]+=scores[finish-1]; row["starts"]+=1
    expected=set(rules["completed_race_keys"])
    if seen!=expected: raise ValueError("result coverage mismatch")
    return list(rows.values())
