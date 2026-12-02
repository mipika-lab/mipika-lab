"""Observed meeting composition; not official eligibility."""
from collections import defaultdict
from datetime import timedelta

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
    def classify(key,daily):
        if {1,2}<=groups[key] or {1,2}<=groups[daily]:
            return "mixed"
        # Only classify fully observed venue-days; not official meeting eligibility.
        venue,day,_=daily
        rows=by_day[venue,day]
        if len(rows)!=12 or {r["race"] for r in rows}!=set(range(1,13)):
            return "unknown"
        if groups[key]=={2} and groups[daily]=={2}:
            return "women_observed_day"
        if groups[key]=={1} and groups[daily]=={1}:
            return "men_observed_day"
        return "unknown"
    return {race:classify(key,daily) for race,(key,daily) in keys.items()}
