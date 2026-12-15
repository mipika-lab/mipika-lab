"""Build pre-race analysis from validated result JSON; never use same-day outcomes."""
import argparse
import datetime as dt
import json
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from parse_racer_sex import composition
from meeting_composition import meeting_compositions
from meeting_st import meeting_st, verified_meeting_start, reviewed_meeting_days, observed_meeting_prefix

def read_races(root):
    seen=set()
    for p in sorted(root.glob("*/*.json")):
        d=json.loads(p.read_text(encoding="utf-8"))
        date=dt.date.fromisoformat(d["date"])
        v,r=d["venue"],d["race"]
        key=(date,v,r)
        if d.get("schema_version")!=1 or not 1<=v<=24 or not 1<=r<=12 or key in seen:
            raise ValueError(f"invalid race: {p}")
        if p.parent.name!=date.strftime("%Y%m%d") or p.name!=f"{v:02}-{r:02}.json":
            raise ValueError(f"path mismatch: {p}")
        entries=d["entries"]
        if sorted(e["lane"] for e in entries)!=list(range(1,7)):
            raise ValueError(f"invalid lanes: {p}")
        if any(not re.fullmatch(r"\d{4}",str(e["registration"])) for e in entries):
            raise ValueError(f"invalid registration: {p}")
        seen.add(key)
        yield date,d

def outcome_patterns(rows):
    """Winner course/method in classified losses; not direct attack attribution."""
    wins = defaultdict(int)
    losses = defaultdict(lambda: defaultdict(int))
    unknown = 0
    methods = {"逃げ":"逃げ","差し":"差し","まくり":"まくり","捲り":"まくり","まくり差し":"まくり差し","捲り差し":"まくり差し","抜き":"抜き","恵まれ":"恵まれ"}
    for e in rows:
        finish = e.get("finish")
        if type(finish) is not int or not 1 <= finish <= 6:
            continue
        method = methods.get(e.get("_winner_method"))
        course = e.get("_winner_course")
        if not method or type(course) is not int or not 1 <= course <= 6:
            unknown += 1
            continue
        if finish == 1:
            wins[method] += 1
        else:
            losses[str(course)][method] += 1
    return dict(winning_methods=dict(wins), loss_by_winner_course={k:dict(v) for k,v in sorted(losses.items())},
                known_losses=sum(sum(v.values()) for v in losses.values()), unknown_outcomes=unknown,
                attribution="race_winner_not_direct_attack")

def other_course_finishes(rows):
    counts=defaultdict(lambda: dict(classified=0,wins=0,top2=0,top3=0))
    for e in rows:
        if type(e.get("finish")) is not int or not 1<=e["finish"]<=6:
            continue
        for course,finish in e.get("_other_finishes",()):
            if type(course) is not int or not 1<=course<=6 or course==e.get("course"):
                continue
            if type(finish) is not int or not 1<=finish<=6:
                continue
            a=counts[str(course)]
            a["classified"]+=1
            a["wins"]+=int(finish==1)
            a["top2"]+=int(finish<=2)
            a["top3"]+=int(finish<=3)
    return dict(counts)

def summarize(rows, include_other=False):
    # Only classified finishes; missing or disqualified finishes are reported separately.
    finishes=[e["finish"] for e in rows if type(e.get("finish")) is int and 1<=e["finish"]<=6]
    starts=[e["st"] for e in rows if e.get("start_status")=="normal" and type(e.get("st")) in (float,int) and math.isfinite(e["st"]) and e["st"]>=0]
    ranks=[e["_st_rank"] for e in rows if e.get("_st_rank") is not None]
    n=len(finishes)
    return dict(starts=len(rows),classified=n,unclassified=len(rows)-n,
        top2=round(100*sum(x<=2 for x in finishes)/n,2) if n else None,
        top3=round(100*sum(x<=3 for x in finishes)/n,2) if n else None,
        wins=sum(x==1 for x in finishes),average_st=round(sum(starts)/len(starts),3) if starts else None,
        average_rank=round(sum(ranks)/len(ranks),2) if ranks else None, rank_samples=len(ranks), win_rate=round(100*sum(x==1 for x in finishes)/n,2) if n else None,
        st_samples=len(starts),denominator="classified_finishes", patterns=outcome_patterns(rows),
        **({"other_course_finishes":other_course_finishes(rows)} if include_other else {}),
        recent_finishes=[dict(date=e["_date"],venue=e["_venue"],race=e["_race"],finish=e.get("finish"),status=e.get("finish_status")) for e in sorted(rows,key=lambda e:(e["_date"],e["_race"],e["_venue"]),reverse=True)[:10]])

def course_adjusted_performance(rows, prior_courses, expectation_cache=None):
    """Compare each classified finish to that racer's same-course history on other motors."""
    residuals=[]
    for e in rows:
        c=e.get("course")
        f=e.get("finish")
        if type(c) is not int or not 1<=c<=6 or type(f) is not int or not 1<=f<=6:
            continue
        day=dt.date.fromisoformat(e["_date"])
        key=(str(e["registration"]),c,day,e["_venue"],e.get("motor_number"))
        if expectation_cache is not None and key in expectation_cache:
            expected=expectation_cache[key]
        else:
            lower=day-dt.timedelta(days=365)
            prior=[x for x in prior_courses.get((str(e["registration"]),c),[])
                   if lower<=dt.date.fromisoformat(x["_date"])<day
                   and (x["_venue"],x.get("motor_number"))!=(e["_venue"],e.get("motor_number"))
                   and type(x.get("finish")) is int and 1<=x["finish"]<=6]
            expected=sum(x["finish"]<=2 for x in prior)/len(prior) if len(prior)>=10 else None
            if expectation_cache is not None:
                expectation_cache[key]=expected
        if expected is None:
            continue
        residuals.append(float(f<=2)-expected)
    return dict(samples=len(residuals), mean_top2_residual=round(sum(residuals)/len(residuals),4) if residuals else None)

def rating_level(score):
    return 5 if score>=80 else 4 if score>=65 else 3 if score>=45 else 2 if score>=25 else 1

def data_rating(stats, recent, adjusted, rows):
    """Provisional descriptive index; not an isolated measure of motor power."""
    out=dict(method="historical_proxy_v2",departure=None,acceleration=None,stretch=None,turn=None,overall=None,
             classified_samples=stats["classified"],exhibition_samples=stats["exhibition_samples"],
             top2=stats["top2"],average_exhibition_rank=stats["average_exhibition_rank"],
             adjusted_samples=adjusted["samples"],recent_samples=recent["classified"])
    # Expose measurement availability even for newly exchanged or unrated motors.
    for metric in ("lap_time","straight_time"):
        out[metric+"_samples"]=sum(e.get("_"+metric+"_rank") is not None for e in rows)
    n,m=stats["classified"],stats["exhibition_samples"]
    if n<20 or m<20 or recent["classified"]<10 or adjusted["samples"]<20 or stats["top2"] is None or stats["average_exhibition_rank"] is None or recent["top2"] is None or adjusted["mean_top2_residual"] is None:
        out["status"]="insufficient_samples"
        return out
    clamp=lambda v:max(0,min(100,v))
    ranks=[e["_exhibition_rank"] for e in rows if e.get("_exhibition_rank") is not None]
    mean=sum(ranks)/len(ranks)
    sd=math.sqrt(sum((x-mean)**2 for x in ranks)/len(ranks))
    # Stability is consistency of exhibition rank, not a direct motor measurement.
    parts=dict(adjusted=clamp(50+100*adjusted["mean_top2_residual"]),
               recent=clamp(50+recent["top2"]-100/3),
               exhibition=clamp(20*(6-stats["average_exhibition_rank"])),
               cycle=clamp(50+stats["top2"]-100/3),
               stability=clamp(100-40*sd))
    weights=dict(adjusted=30,recent=25,exhibition=20,cycle=15,stability=10)
    for metric in ("lap_time","straight_time"):
        values=[e["_"+metric+"_rank"] for e in rows if e.get("_"+metric+"_rank") is not None]
        out[metric+"_samples"]=len(values)
        if len(values)>=10:
            parts[metric]=clamp(20*(6-sum(values)/len(values)))
            weights[metric]=10
    score=sum(parts[k]*weights[k] for k in weights)/sum(weights.values())
    out.update(status="provisional",components=parts,weights=weights,score_100=round(score,4),overall=rating_level(score),
               adjusted_top2_delta=round(100*adjusted["mean_top2_residual"],2),
               exhibition_rank_sd=round(sd,3), individual_foot_status="not_measured")
    return out

def motor_summary(rows, since, as_of, prior_courses=None, expectation_cache=None):
    if since is None:
        records=sorted((e for e in rows if as_of-dt.timedelta(days=365) <= dt.date.fromisoformat(e["_date"]) < as_of),key=lambda e:(e["_date"],e["_race"]),reverse=True)
        history=[dict(date=e["_date"],race=e["_race"],registration=str(e["registration"]),meeting_title=e.get("_meeting_title"),meeting_day=e.get("_meeting_day"),name=e.get("name"),course=e.get("course"),finish=e.get("finish"),finish_status=e.get("finish_status"),st=e.get("st"),start_status=e.get("start_status"),exhibition_time=e.get("exhibition_time"),exhibition_rank=e.get("_exhibition_rank"),parts_replaced=e.get("parts_replaced"),new_propeller=e.get("new_propeller")) for e in records]
        return {"status":"exchange_date_unverified","unverified_usage_history":history,"unverified_history_scope":"same_venue_number_last_365_days"}
    rows=[e for e in rows if since <= dt.date.fromisoformat(e["_date"]) < as_of]
    recent=[e for e in rows if dt.date.fromisoformat(e["_date"]) >= as_of-dt.timedelta(days=30)]
    def stats(items):
        out=summarize(items)
        times=[e["_exhibition_rank"] for e in items if e.get("_exhibition_rank") is not None]
        out["average_exhibition_rank"]=round(sum(times)/len(times),2) if times else None
        out["exhibition_samples"]=len(times)
        return out
    ordered=sorted(rows,key=lambda e:(e["_date"],e["_race"]),reverse=True)
    history=[dict(date=e["_date"],race=e["_race"],registration=str(e["registration"]),
                  meeting_title=e.get("_meeting_title"),meeting_day=e.get("_meeting_day"),name=e.get("name"),lane=e.get("lane"),course=e.get("course"),
                  finish=e.get("finish"),finish_status=e.get("finish_status"),
                  st=e.get("st"),start_status=e.get("start_status"),
                  exhibition_time=e.get("exhibition_time"),exhibition_rank=e.get("_exhibition_rank"))
             for e in ordered]
    covered=stats(rows)
    adjusted=course_adjusted_performance(rows,prior_courses or {},expectation_cache)
    recent_stats=stats(recent)
    return {"status":"verified_cycle", "cycle_start":since.isoformat(), "covered":covered,
            "ai_rating":data_rating(covered,recent_stats,adjusted,rows), "course_adjusted":adjusted,
            "last_30_days":recent_stats,"previous_record":history[0] if history else None,
            "usage_history":history,"usage_history_scope":"verified_cycle_before_target_date",
            "first_observed_date":history[-1]["date"] if history else None,
            "history_count":len(history),"completeness":"not_verified"}

def high_grade_days():
    path=Path(__file__).resolve().parent.parent/"data/metadata/high_grade_calendar.json"
    calendar=json.loads(path.read_text(encoding="utf-8"))
    selected=set()
    ambiguous=set()
    for event in calendar["events"]:
        if event["grade"] not in ("SG","PG1","G1"):
            continue
        day=dt.date.fromisoformat(event["start"])
        end=dt.date.fromisoformat(event["end"])
        while day<=end:
            key=(day,event["venue"])
            (ambiguous if event["ambiguous_race_grade"] else selected).add(key)
            day+=dt.timedelta(days=1)
    return selected-ambiguous, ambiguous

def calendar_title(value):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", value or "")).replace("_","")

def event_index(filename):
    path=Path(__file__).resolve().parent.parent/"data/metadata"/filename
    out=defaultdict(list)
    for event in json.loads(path.read_text(encoding="utf-8"))["events"]:
        day=dt.date.fromisoformat(event["start"])
        end=dt.date.fromisoformat(event["end"])
        while day<=end:
            out[day,event["venue"]].append(event)
            day+=dt.timedelta(days=1)
    return out

def title_matches(event,title):
    t=calendar_title(title)
    if not t: return False
    if t in {calendar_title(x) for x in event.get("reviewed_titles",[])}: return True
    if event.get("category")=="AL":
        return "オールレディース" in t or t.startswith("AL")
    if event.get("category")=="VS":
        number=re.search(r"第(\d+)戦",event["title"])
        return bool(number and ("ヴィーナス" in t or t.startswith("VS")) and ("第"+number.group(1)+"戦") in t)
    name=calendar_title(event["title"])
    if name=="グランプリグランプリシリーズ":
        return "グランプリ" in t
    return bool(name and name in t)

def reviewed_race_index():
    path=Path(__file__).resolve().parent.parent/"data/metadata/reviewed_race_grades.json"
    out={}
    for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
        if len(row["grades"])!=12 or any(g not in ("SG","PG1","G1","G2","G3") for g in row["grades"]):
            raise ValueError("invalid reviewed grade schedule")
        for race,grade in enumerate(row["grades"],1):
            key=(dt.date.fromisoformat(row["date"]),row["venue"],race)
            if key in out: raise ValueError("duplicate reviewed race")
            out[key]=(calendar_title(row["title"]),grade,race in row["women"])
    return out

def reviewed_race(index,day,r):
    row=index.get((day,r["venue"],r["race"]))
    return row if row and row[0]==calendar_title(r.get("meeting_title")) else None

def saved_equipment(day,race,root):
    """Read equipment independently of timing availability, with six-lane identity checks."""
    if root is None:return {}
    v,n=race["venue"],race["race"]
    key=day.strftime("%Y%m%d")
    name=f"{v:02}-{n:02}.json"
    expected={e["lane"]:e for e in race["entries"]}
    if len(race["entries"])!=6 or set(expected)!=set(range(1,7)):return {}
    snapshots=[]
    for folder in (root,root.parent/"exhibition-partial",root.parent/"exhibition-recovered",root.parent/"exhibition-equipment"):
        try:
            d=json.loads((folder/key/name).read_text(encoding="utf-8"))
            if (d.get("schema_version"),d.get("date"),d.get("venue"),d.get("race"))!=(1,day.isoformat(),v,n):continue
            if d.get("source") not in ("official_pre_race","official_post_deadline"):continue
            stamp=dt.datetime.fromisoformat(d["observed_at"])
            if stamp.utcoffset() is None or stamp.astimezone(dt.timezone(dt.timedelta(hours=9))).date()!=day:continue
            rows=d["entries"]
            if len(rows)!=6 or {e["lane"] for e in rows}!=set(expected):continue
            if any(str(e["registration"])!=str(expected[e["lane"]]["registration"]) or e["motor_number"]!=expected[e["lane"]].get("motor_number") for e in rows):continue
            snapshots.append((stamp,rows))
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    result={}
    for _,rows in sorted(snapshots,key=lambda x:x[0]):
        for e in rows:
            lane=e["lane"]
            parts=e.get("parts_replaced")
            prop=e.get("new_propeller")
            if isinstance(parts,str):result.setdefault(lane,{})["parts_replaced"]=parts
            if type(prop) is bool:result.setdefault(lane,{})["new_propeller"]=prop
    return result

def saved_exhibition_ranks(day,race,root):
    """Use saved pre-race measurements only after matching all six result identities."""
    if root is None:return {}
    v,n=race["venue"],race["race"]
    key=day.strftime("%Y%m%d")
    try:
        d=json.loads((root/key/f"{v:02}-{n:02}.json").read_text(encoding="utf-8"))
        if (d.get("schema_version"),d.get("date"),d.get("venue"),d.get("race"),d.get("source"))!=(1,day.isoformat(),v,n,"official_pre_race"):return {}
        stamp=dt.datetime.fromisoformat(d["observed_at"])
        if stamp.utcoffset() is None or stamp.astimezone(dt.timezone(dt.timedelta(hours=9))).date()!=day:return {}
        entries={e["lane"]:e for e in d["entries"]}
        if len(d["entries"])!=6 or set(entries)!=set(range(1,7)):return {}
        for e in race["entries"]:
            x=entries[e["lane"]]
            if str(x["registration"])!=str(e["registration"]) or x["motor_number"]!=e.get("motor_number"):return {}
        out={}
        equipment={}
        for lane, row in entries.items():
            parts=row.get("parts_replaced")
            prop=row.get("new_propeller")
            if isinstance(parts,str) or type(prop) is bool:
                equipment[lane]=dict(parts_replaced=parts if isinstance(parts,str) else None,new_propeller=prop if type(prop) is bool else None)
        if equipment:out["equipment"]=equipment
        original=d.get("original_exhibition_candidate") or {}
        original_rows={}
        keydate=day.strftime("%Y%m%d")
        urls={12:f"https://www.boatrace-suminoe.jp/asp/kyogi/12/sp/yoso05{n:02}.htm",13:f"https://www.boatrace-amagasaki.jp/modules/yosou/group-cyokuzen.php?day={keydate}&race={n}&kind=2&if=1",18:f"https://www.boatrace-tokuyama.jp/tenji-keisoku/m/?day={keydate}&race={n}"}
        if (original.get("schema_version"),original.get("date"),original.get("venue"),original.get("race"))==(1,day.isoformat(),v,n) and original.get("source_url")==urls.get(v) and v in urls and original.get("status") in ("complete","partial"):
            try:
                collected=dt.datetime.fromisoformat(original["collected_at"])
                rows=original["rows"]
                if collected.utcoffset() is not None and collected.astimezone(dt.timezone(dt.timedelta(hours=9))).date()==day and len(rows)==6 and {x["boat"] for x in rows}==set(range(1,7)):
                    original_rows={x["boat"]:x for x in rows}
            except (ValueError,KeyError,TypeError,AttributeError):pass
        for metric in ("exhibition_time","lap_time","straight_time"):
            vals=[entries[i].get(metric) for i in range(1,7)]
            if metric!="exhibition_time" and original_rows and not all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in vals):
                vals=[original_rows[i].get(metric) for i in range(1,7)]
            if all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in vals):
                out[metric]={i:1+sum(x<vals[i-1] for x in vals)+(vals.count(vals[i-1])-1)/2 for i in range(1,7)}
        return out
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return {}

def build(programs,results,as_of,days=365,motor_cycles=None,meeting_starts=None,meeting_calendars=None,racer_roster=None,exhibition_root=Path("data/exhibition"),persistent_summary_cache=None,persistent_motor_cache=None):
    if days<1: raise ValueError("days must be positive")
    start=as_of-dt.timedelta(days=days)
    overall=defaultdict(list)
    courses=defaultdict(list)
    local=defaultdict(list)
    escape_courses=defaultdict(list)
    graded_courses=defaultdict(list)
    graded_days, ambiguous_grade_days=high_grade_days()
    grade_index=event_index('high_grade_calendar.json')
    women_index=event_index('women_meeting_calendar.json')
    reviewed_index=reviewed_race_index()
    calendar_counts=defaultdict(int)
    calendar_women_courses=defaultdict(list)
    calendar_grade_courses=defaultdict(list)
    composition_courses=defaultdict(list)
    composition_counts=defaultdict(int)
    dates=set()
    motors=defaultdict(list)
    prior_courses=defaultdict(list)
    motor_cycles=motor_cycles or {}
    programs=list(programs)
    wanted_motors={(d['venue'],e.get('motor_number')) for day,d in programs if day==as_of for e in d['entries']}
    results=list(results)
    meeting_categories=meeting_compositions(results,racer_roster or {},as_of)
    meeting_courses=defaultdict(list)
    meeting_counts=defaultdict(int)
    meeting_starts=meeting_starts or {}
    meeting_calendars=meeting_calendars or {}
    history_floor=min([start]+list(motor_cycles.values()))-dt.timedelta(days=365)
    for day,d in results:
        if day>=as_of: continue
        in_window=day>=start
        cycle=motor_cycles.get(d['venue'])
        in_cycle=cycle is not None and day>=cycle
        if day<history_floor: continue
        if in_window: dates.add(day)
        category=composition([e['registration'] for e in d['entries'] if e.get('start_status')!='absent'],racer_roster or {}) if in_window else None
        if in_window: composition_counts[category or 'unknown']+=1
        meeting_category=meeting_categories.get((day,d['venue'],d['race']),'unknown')
        if in_window: meeting_counts[meeting_category]+=1
        key=(day,d["venue"])
        title=d.get("meeting_title")
        grade_match=key in graded_days and any(title_matches(x,title) for x in grade_index.get(key,[]) if x["grade"] in ("SG","PG1","G1") and not x["ambiguous_race_grade"])
        women_match=meeting_category=="women_observed_day" and any(not x.get("ambiguous") and title_matches(x,title) for x in women_index.get(key,[]))
        review=reviewed_race(reviewed_index,day,d)
        if review:
            grade_match=review[1] in ("SG","PG1","G1")
            women_match=review[2] and category=="women"
        if in_window:
            if review: calendar_counts["reviewed_grade_"+review[1]]+=1
            if grade_match: calendar_counts["grade_matched"]+=1
            elif key in graded_days: calendar_counts["grade_title_unmatched"]+=1
            if key in ambiguous_grade_days and not review: calendar_counts["grade_ambiguous"]+=1
            if women_match: calendar_counts["women_matched"]+=1
            elif key in women_index and not review: calendar_counts["women_unmatched"]+=1
            elif meeting_category=="women_observed_day": calendar_counts["women_not_in_calendar"]+=1
        winners=[e for e in d["entries"] if e.get("finish")==1]
        winner=winners[0] if len(winners)==1 else {}
        exhibition=[x["exhibition_time"] for x in d["entries"] if type(x.get("exhibition_time")) in (int,float) and math.isfinite(x["exhibition_time"]) and x["exhibition_time"]>0]
        needs_motor=in_cycle and any((d['venue'],e.get('motor_number')) in wanted_motors for e in d['entries'])
        saved=saved_exhibition_ranks(day,d,exhibition_root) if needs_motor else {}
        if needs_motor:
            equipment=saved_equipment(day,d,exhibition_root)
            if equipment:saved["equipment"]=equipment
        normal=[x for x in d["entries"] if x.get("start_status")=="normal" and type(x.get("st")) in (int,float) and math.isfinite(x["st"]) and x["st"]>=0]
        other_finishes=tuple((x.get("course"),x.get("finish")) for x in d["entries"]) if in_window else ()
        for entry in d["entries"]:
            e=dict(entry, _other_finishes=other_finishes, _date=day.isoformat(), _venue=d["venue"], _race=d["race"], _meeting_title=d.get("meeting_title"), _meeting_day=d.get("meeting_day"), _winner_course=winner.get("course"), _winner_method=d.get("winning_method") if winner else None)
            e.update(saved.get("equipment",{}).get(e["lane"],{}))
            e["_st_rank"]=1+sum(x["st"]<e["st"] for x in normal) if entry in normal else None
            reg=str(e["registration"])
            if in_window: overall[reg].append(e)
            t=e.get("exhibition_time")
            e["_exhibition_rank"]=1+sum(x<t for x in exhibition)+(exhibition.count(t)-1)/2 if len(exhibition)==6 and type(t) in (int,float) and t in exhibition else None
            if e["_exhibition_rank"] is None:e["_exhibition_rank"]=saved.get("exhibition_time",{}).get(e["lane"])
            for metric in ("lap_time","straight_time"):
                e["_"+metric+"_rank"]=saved.get(metric,{}).get(e["lane"])
            m=e.get("motor_number")
            if (in_cycle or (cycle is None and day>=as_of-dt.timedelta(days=365))) and type(m) is int and m>0 and e.get("start_status")!="absent":
                if (d['venue'],m) in wanted_motors:
                    motors[d["venue"],m].append(e)
            c=e.get("course")
            if type(c) is int and 1<=c<=6:
                prior_courses[reg,c].append(e)
            if in_window and type(c) is int and 1<=c<=6:
                courses[reg,c].append(e)
                local[reg,d["venue"],c].append(e)
                if (day,d["venue"]) in graded_days:
                    graded_courses[reg,c].append(e)
                if grade_match and e.get('start_status')!='absent': calendar_grade_courses[reg,c].append(e)
                if women_match and e.get('start_status')!='absent': calendar_women_courses[reg,c].append(e)
                if meeting_category in ('mixed','women_observed_day'):
                    meeting_courses[meeting_category,reg,c].append(e)
                if category in ('women','mixed'):
                    composition_courses[category,reg,c].append(e)
                if winner.get('course') == 1 and d.get('winning_method') == '逃げ':
                    escape_courses[reg,c].append(e)
    motor_cache={}
    expectation_cache={}
    # Meeting queries are venue-local; retain only the relevant dates, including reviewed postponements.
    meeting_results=defaultdict(list)
    for rd,record in results:
        venue=record['venue']
        calendar=meeting_calendars.get(venue,{})
        if as_of-dt.timedelta(days=30)<=rd<=as_of or rd in calendar or (venue in meeting_starts and meeting_starts[venue]<=rd<=as_of):
            meeting_results[venue].append((rd,record))
    eligible_cache={}
    summary_cache={}
    def cached_summary(rows,include_other=False):
        key=(id(rows),include_other)
        if key not in summary_cache:
            summary_cache[key]=persistent_summary_cache.get(rows,include_other,summarize) if persistent_summary_cache is not None else summarize(rows,include_other)
        return summary_cache[key]
    for day,d in programs:
        if day!=as_of: continue
        entries=[]
        venue_results=meeting_results[d["venue"]]
        meeting_start=meeting_starts.get(d['venue'])
        number=d.get("meeting_day")
        if meeting_start is None:
            meeting_start=verified_meeting_start(venue_results,d["venue"],day,d["race"],number)
        eligible_key=(d["venue"],day,number if type(number) is int else None)
        if eligible_key not in eligible_cache:
            eligible_cache[eligible_key]=[(rd,r) for rd,r in venue_results if rd<day or (type(number) is int and r.get("meeting_day")==number)]
        eligible=eligible_cache[eligible_key]
        series_scope="before_target_race"
        if meeting_start is None:
            meeting_start=verified_meeting_start(venue_results,d["venue"],day,1,number)
            eligible=[(rd,r) for rd,r in eligible if rd<day]
            series_scope="through_previous_day"
        calendar=meeting_calendars.get(d["venue"])
        if calendar is not None:
            reviewed=reviewed_meeting_days(venue_results,d["venue"],day,d["race"],number,calendar)
            series_scope="before_target_race"
            if reviewed is None:
                reviewed=reviewed_meeting_days(venue_results,d["venue"],day,1,number,calendar)
                series_scope="through_previous_day"
            meeting_start,eligible=reviewed if reviewed is not None else (None,[])
        if calendar is None and (meeting_start is None or series_scope=="through_previous_day"):
            observed=observed_meeting_prefix(venue_results,d["venue"],day,d["race"],number)
            if observed is not None:
                meeting_start,eligible,series_scope=observed
        series=meeting_st(eligible,d['venue'],meeting_start,day,d['race']) if meeting_start is not None else {}
        for stats in series.values():
            stats["scope"]=series_scope
        for e in d["entries"]:
            reg=str(e["registration"]); lane=e["lane"]
            motor_key=(d["venue"],e.get("motor_number"))
            if motor_key not in motor_cache:
                motor_rows=motors[motor_key]
                since=motor_cycles.get(d["venue"])
                if persistent_motor_cache is not None:
                    motor_cache[motor_key]=persistent_motor_cache.get_motor(motor_rows,since,as_of,prior_courses,lambda: motor_summary(motor_rows,since,as_of,prior_courses,expectation_cache))
                else:
                    motor_cache[motor_key]=motor_summary(motor_rows,since,as_of,prior_courses,expectation_cache)
            entries.append(dict(lane=lane,registration=reg,motor_number=e.get('motor_number'),
                motor_history=motor_cache[motor_key],
                series_st=series.get(reg),
                overall=cached_summary(overall[reg]),
                courses={str(c):cached_summary(courses[reg,c], include_other=True) for c in range(1,7)},
                local_courses={str(c):cached_summary(local[reg,d["venue"],c], include_other=True) for c in range(1,7)},
                escape_courses={str(c):cached_summary(escape_courses[reg,c]) for c in range(1,7)},
                women_courses={str(c):cached_summary(composition_courses['women',reg,c], include_other=True) for c in range(1,7)} if racer_roster else None,
                mixed_courses={str(c):cached_summary(composition_courses['mixed',reg,c], include_other=True) for c in range(1,7)} if racer_roster else None,
                observed_mixed_meeting_courses={str(c):cached_summary(meeting_courses['mixed',reg,c], include_other=True) for c in range(1,7)} if racer_roster else None,
                observed_women_meeting_courses={str(c):cached_summary(meeting_courses['women_observed_day',reg,c], include_other=True) for c in range(1,7)} if racer_roster else None,
                calendar_women_courses={str(c):cached_summary(calendar_women_courses[reg,c], include_other=True) for c in range(1,7)} if racer_roster else None,
                calendar_high_grade_courses={str(c):cached_summary(calendar_grade_courses[reg,c]) for c in range(1,7)},
                candidate_high_grade_courses={str(c):cached_summary(graded_courses[reg,c]) for c in range(1,7)},
                assumed_course=cached_summary(courses[reg,lane]),
                local_assumed_course=cached_summary(local[reg,d["venue"],lane])))
        yield dict(schema_version=1,date=day.isoformat(),venue=d["venue"],race=d["race"],
            history_start=start.isoformat(),history_end_exclusive=as_of.isoformat(),
            available_result_days=len(dates),course_basis="actual_result_course",
            composition_basis='actual_participant_sex_not_meeting_type',composition_race_counts=dict(composition_counts),
            high_grade_scope="candidate_calendar_not_independently_verified",
            calendar_match_basis="date_venue_title_and_women_observation_with_reviewed_race_grades",calendar_match_counts=dict(calendar_counts),
            observed_meeting_basis='observed_participants_and_reviewed_program_days_before_target_date_not_official_eligibility',observed_meeting_race_counts=dict(meeting_counts),
            entries=entries)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date",type=dt.date.fromisoformat)
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--results",type=Path,default=Path("data/results"))
    p.add_argument("--output",type=Path,default=Path("data/analysis"))
    p.add_argument("--days",type=int,default=365)
    p.add_argument("--motor-cycles",type=Path,help="Verified venue-to-current-cycle-start date JSON, as of target date")
    a=p.parse_args()
    cycles={}
    if a.motor_cycles:
        for k,v in json.loads(a.motor_cycles.read_text(encoding="utf-8")).items():
            venue=int(k)
            day=dt.date.fromisoformat(v)
            if not 1<=venue<=24 or day>a.date:
                raise ValueError("invalid motor cycle")
            cycles[venue]=day
    records=list(build(read_races(a.programs),read_races(a.results),a.date,a.days,cycles))
    if not records: raise ValueError("no program races for requested date")
    dest=a.output/a.date.strftime("%Y%m%d");dest.mkdir(parents=True,exist_ok=True)
    for d in records:
        (dest/f'{d["venue"]:02}-{d["race"]:02}.json').write_text(json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(f"{len(records)} analysis files")

if __name__=="__main__":
    main()
