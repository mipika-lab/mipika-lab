"""Refresh opponent statistics for existing race cards from cached official results."""
import datetime as dt
import json
from collections import defaultdict
from pathlib import Path
from collect_results import unpack,atomic
from parse_results import parse
from build_analysis import summarize,meeting_compositions,composition,event_index,title_matches,reviewed_race_index,reviewed_race

def main():
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    root=Path("data/analysis")
    cache=Path(".local/k-archives")
    roster=json.loads(Path("data/metadata/racer-sex.json").read_text())
    dates=[today-dt.timedelta(days=i) for i in range(1,366)]
    results=[]
    available=[]
    for day in dates:
        p=cache/day.strftime("k%y%m%d.lzh")
        if not p.exists():continue
        try:
            rejected=[]
            records=parse(unpack(p,day),str(day),rejected)
            results.extend((day,d) for d in records.values())
            available.append(day)
            if rejected:print(day,"quarantined",len(rejected))
        except Exception as e:print(day,"skipped",str(e))
    if not results:raise ValueError("No validated cached results")
    print("Cached result days",len(available),"/365; races",len(results),flush=True)
    meetings=meeting_compositions(results,roster,today)
    women_index=event_index("women_meeting_calendar.json")
    reviews=reviewed_race_index()
    groups=defaultdict(list)
    for day,d in results:
        v=d["venue"]
        entrants=d["entries"]
        winner=[e for e in entrants if e.get("finish")==1]
        winner=winner[0] if len(winner)==1 else {}
        category=composition([e["registration"] for e in entrants if e.get("start_status")!="absent"],roster)
        meeting=meetings.get((day,v,d["race"]))
        wm=meeting=="women_observed_day" and any(not x.get("ambiguous") and title_matches(x,d.get("meeting_title")) for x in women_index.get((day,v),[]))
        review=reviewed_race(reviews,day,d)
        if review:wm=review[2] and category=="women"
        finishes=tuple((e.get("course"),e.get("finish")) for e in entrants)
        normal=[e for e in entrants if e.get("start_status")=="normal" and isinstance(e.get("st"),(int,float)) and e["st"]>=0]
        for e in entrants:
            c=e.get("course")
            if type(c) is not int or not 1<=c<=6:continue
            reg=str(e["registration"])
            row=dict(e,_date=str(day),_venue=v,_race=d["race"],_winner_course=winner.get("course"),_winner_method=d.get("winning_method") if winner else None,_other_finishes=finishes,_st_rank=1+sum(x["st"]<e["st"] for x in normal) if e in normal else None)
            for key,venue in [("courses",0),("local_courses",v)]+([("women_courses",0)] if category=="women" else [("mixed_courses",0)] if category=="mixed" else [])+([("observed_mixed_meeting_courses",0)] if meeting=="mixed" else [])+([("calendar_women_courses",0)] if wm else []):
                groups[key,venue,reg,c].append(row)
    from functools import lru_cache
    @lru_cache(None)
    def stats(key,venue,reg,c):
        return summarize(groups[key,venue,reg,c],include_other=True)
    files=list((root/today.strftime("%Y%m%d")).glob("??-??.json"))
    if not files:raise ValueError("No current race analysis cards")
    for p in files:
        d=json.loads(p.read_text())
        if d["date"]!=str(today):raise ValueError("Card date mismatch")
        for e in d["entries"]:
            for key in ("courses","local_courses","women_courses","mixed_courses","observed_mixed_meeting_courses","calendar_women_courses"):
                old=e.get(key)
                if not isinstance(old,dict):continue
                for c in range(1,7):
                    a=old.get(str(c))
                    if not isinstance(a,dict):continue
                    b=stats(key,d["venue"] if key=="local_courses" else 0,str(e["registration"]),c)
                    # Do not combine samples from different historical coverage.
                    if all(a.get(k)==b.get(k) for k in ("starts","classified","wins","patterns")):
                        a["other_course_finishes"]=b["other_course_finishes"]
        d["course_detail_cache_coverage"]={"available_days":len(available),"expected_days":365}
        atomic(p,(json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n").encode())
    print("Updated cards",len(files))
if __name__=="__main__":main()
