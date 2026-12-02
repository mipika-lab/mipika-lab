"""Observed meeting composition; not official eligibility."""
from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path

def meeting_compositions(races, roster, as_of):
    by_day=defaultdict(list)
    for day,r in races:
        if day<as_of:
            by_day[r["venue"],day].append(r)
    groups=defaultdict(set)
    keys={}
    for (venue,day),rows in sorted(by_day.items()):
        titles={r["meeting_title"].strip() for r in rows if r.get("meeting_title")}
        numbers={r["meeting_day"] for r in rows if type(r.get("meeting_day")) is int and 1<=r["meeting_day"]<=15}
        # A mixed day proves mixed participation even without a meeting label.
        daily=(venue,day,"daily")
        key=daily
        if len(titles)==1 and len(numbers)==1:
            key=(venue,day-timedelta(days=next(iter(numbers))-1),next(iter(titles)))
        sexes={roster.get(str(e["registration"])) for r in rows for e in r["entries"] if e.get("start_status")!="absent"}
        groups[key].update(sexes)
        groups[daily].update(sexes)
        for r in rows:
            keys[day,venue,r["race"]]=(key,daily)
    # Join consecutive venue-days with identical, nonempty meeting title.
    # Never join across an observed new first day or contradictory day numbers.
    adjacent={}
    previous={}
    for (venue,day),rows in sorted(by_day.items()):
        titles={r["meeting_title"].strip() for r in rows if r.get("meeting_title")}
        numbers={r["meeting_day"] for r in rows if type(r.get("meeting_day")) is int and 1<=r["meeting_day"]<=15}
        title=next(iter(titles)) if len(titles)==1 else None
        number=next(iter(numbers)) if len(numbers)==1 else None
        old=previous.get(venue)
        if title and old and old[0]==day-timedelta(days=1) and old[1]==title and number!=1 and (number is None or old[2] is None or number==old[2]+1):
            component=old[3]
        else:
            component=(venue,day,"adjacent")
        daily=(venue,day,"daily")
        adjacent[daily]=component
        groups[component].update(groups[daily])
        previous[venue]=(day,title,number,component)
    evidence_path=Path(__file__).resolve().parent.parent/"data/metadata/reviewed_program_composition.json"
    reviewed={}
    if evidence_path.exists():
        for row in json.loads(evidence_path.read_text(encoding="utf-8"))["rows"]:
            reviewed[row["date"],row["venue"]]=row
    def classify(key,daily):
        if {1,2}<=groups[key] or {1,2}<=groups[daily] or {1,2}<=groups[adjacent[daily]]:
            return "mixed"
        # Only classify fully observed venue-days; not official meeting eligibility.
        venue,day,_=daily
        rows=by_day[venue,day]
        evidence=reviewed.get((day.isoformat(),venue))
        if evidence and evidence["sex"] in (1,2) and groups[daily]=={evidence["sex"]} and all(r.get("meeting_title")==evidence["title"] for r in rows):
            return "women_observed_day" if evidence["sex"]==2 else "men_observed_day"
        if len(rows)!=12 or {r["race"] for r in rows}!=set(range(1,13)):
            return "unknown"
        if groups[key]=={2} and groups[daily]=={2}:
            return "women_observed_day"
        if groups[key]=={1} and groups[daily]=={1}:
            return "men_observed_day"
        return "unknown"
    return {race:classify(key,daily) for race,(key,daily) in keys.items()}
