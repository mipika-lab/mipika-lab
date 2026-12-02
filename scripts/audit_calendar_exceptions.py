"""Audit only calendar exclusions; no downloads or production publication."""
import datetime as dt
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict
from build_analysis import read_races, event_index, high_grade_days, title_matches
from meeting_composition import meeting_compositions

def main():
    target=dt.date.fromisoformat(sys.argv[1])
    root=Path(".local")
    roster=json.loads(Path("data/metadata/racer-sex.json").read_text())
    races=[(d,r) for d,r in read_races(root/"results") if target-dt.timedelta(days=365)<=d<target]
    if len({d for d,r in races})!=365:
        raise ValueError("Incomplete cached result coverage; do not download or infer missing records")
    categories=meeting_compositions(races,roster,target)
    women=event_index("women_meeting_calendar.json")
    grade=event_index("high_grade_calendar.json")
    selected,ambiguous=high_grade_days()
    groups=defaultdict(list)
    counts=Counter()
    for day,r in races:
        key=(day,r["venue"])
        title=r.get("meeting_title")
        category=categories.get((day,r["venue"],r["race"]),"unknown")
        wm=category=="women_observed_day" and any(not e.get("ambiguous") and title_matches(e,title) for e in women.get(key,[]))
        gm=key in selected and any(title_matches(e,title) for e in grade.get(key,[]) if e["grade"] in ("SG","PG1","G1") and not e["ambiguous_race_grade"])
        reasons=[]
        if wm: counts["women_matched"]+=1
        elif key in women:
            reasons.append("women_ambiguous" if all(e.get("ambiguous") for e in women[key]) else "women_composition_mismatch" if category!="women_observed_day" else "women_title_mismatch")
        elif category=="women_observed_day": reasons.append("women_not_in_calendar")
        if gm: counts["grade_matched"]+=1
        elif key in selected: reasons.append("grade_title_mismatch")
        if key in ambiguous: reasons.append("grade_ambiguous")
        for reason in reasons:
            counts[reason]+=1
            groups[(str(day),r["venue"],reason,str(title),category)].append(r["race"])
    report=[dict(date=d,venue=v,reason=reason,title=t,composition=c,races=sorted(rs),expected_women=women.get((dt.date.fromisoformat(d),v),[]),expected_grade=grade.get((dt.date.fromisoformat(d),v),[])) for (d,v,reason,t,c),rs in sorted(groups.items())]
    out=dict(total=len(races),counts=dict(counts),exceptions=report)
    dest=root/"reports"/"calendar-exceptions.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    print("CALENDAR_EXCEPTION_AUDIT",json.dumps(out,ensure_ascii=False))
if __name__=="__main__":
    main()
