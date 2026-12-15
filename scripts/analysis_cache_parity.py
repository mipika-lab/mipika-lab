"""Compare target-race analysis without exposing individual source data."""
def compare(cached, reference):
    def index(records):
        out={}
        for row in records:
            key=(row["date"],row["venue"],row["race"])
            if key in out:
                raise ValueError("duplicate analysis race")
            out[key]=row
        return out
    a,b=index(cached),index(reference)
    differences=[]
    for key in sorted(a.keys() | b.keys()):
        if key not in a or key not in b:
            differences.append({"race":list(key),"fields":["missing_race"]})
        elif a[key]!=b[key]:
            fields=sorted(k for k in a[key].keys() | b[key].keys() if k not in a[key] or k not in b[key] or a[key][k]!=b[key][k])
            differences.append({"race":list(key),"fields":fields})
    return {"passed":not differences,"cached_races":len(a),"reference_races":len(b),"venues":sorted({k[1] for k in b}),"differences":differences}


def validate_analysis(records, day):
    """Check independently observable arithmetic and temporal invariants."""
    import datetime as dt
    import math
    errors=[]
    motors={}
    def check(ok, key, field):
        if not ok:
            errors.append({"race":list(key),"field":field})
    def stats(s,key,field):
        n=s["classified"]
        check(s["starts"]==n+s["unclassified"] and 0<=s["wins"]<=n,key,field+".counts")
        check(s["win_rate"]==(round(100*s["wins"]/n,2) if n else None),key,field+".win_rate")
        if n:
            check(0<=s["win_rate"]<=s["top2"]<=s["top3"]<=100,key,field+".rates")
        else:
            check(s["top2"] is None and s["top3"] is None,key,field+".empty")
        check(0<=s["st_samples"]<=s["starts"] and 0<=s["rank_samples"]<=s["starts"],key,field+".samples")
        if s["average_rank"] is not None:
            check(1<=s["average_rank"]<=6,key,field+".average_rank")
        for h in s["recent_finishes"]:
            check(h["date"]<day.isoformat(),key,field+".recent_date")
    for row in records:
        key=(row["date"],row["venue"],row["race"])
        check(row["history_end_exclusive"]==day.isoformat() and row["history_start"]==(day-dt.timedelta(days=365)).isoformat(),key,"history_window")
        for e in row["entries"]:
            prefix=f'lane{e["lane"]}'
            for name,value in e.items():
                if isinstance(value,dict) and "classified" in value:
                    stats(value,key,prefix+"."+name)
                elif isinstance(value,dict) and (name.endswith("_courses") or name=="courses"):
                    if isinstance(value,dict):
                        for course,s in value.items():
                            if isinstance(s,dict) and "classified" in s:stats(s,key,prefix+"."+name+"."+course)
            m=e["motor_history"]
            motor_key=(row["venue"],e["motor_number"])
            if motor_key in motors:
                check(motors[motor_key]==m,key,prefix+".motor_consistency")
                continue
            motors[motor_key]=m
            if m["status"]=="verified_cycle":
                history=m["usage_history"]
                check(m["history_count"]==len(history)==m["covered"]["starts"],key,prefix+".motor_count")
                check(all(m["cycle_start"]<=h["date"]<day.isoformat() for h in history),key,prefix+".motor_cycle")
                check(m["previous_record"]==(history[0] if history else None),key,prefix+".motor_previous")
                stats(m["covered"],key,prefix+".motor_covered")
                stats(m["last_30_days"],key,prefix+".motor_recent")
                check(m["last_30_days"]["starts"]==sum(h["date"]>=(day-dt.timedelta(days=30)).isoformat() for h in history),key,prefix+".motor_recent_count")
                rating=m["ai_rating"]
                if rating["overall"] is not None:
                    weights=rating["weights"]
                    components=rating["components"]
                    score=sum(components[k]*w for k,w in weights.items())/sum(weights.values())
                    from build_analysis import rating_level
                    check(math.isclose(rating["score_100"],score,abs_tol=0.000051) and rating["overall"]==rating_level(score),key,prefix+".motor_score")
    return {"passed":not errors,"races":len(records),"distinct_motors":len(motors),"errors":errors}
