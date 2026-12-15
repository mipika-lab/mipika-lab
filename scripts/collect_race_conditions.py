"""Collect race-specific official weather and reviewed JMA reference tides."""
import datetime as dt
import json
import time
import os
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from extract_water_weather_v2 import parse_weather
from collect_exhibition import verify_race_identity, parse, parse_start_order
from collect_venue_tide_v2 import attach_tides
from collect_official_tide import attach_official
JST=dt.timezone(dt.timedelta(hours=9))

from batch_exhibition import valid_cached_entries, valid_order

def exhibition_status(row,day,now):
    if row['status']=='cancelled':return 'cancelled'
    v,n=row['venue'],row['race']
    key=day.replace('-','')
    deadline=dt.datetime.fromisoformat(day+'T'+row['deadline']+':00+09:00')
    try:
        p=json.loads(Path(f'data/programs/{key}/{v:02}-{n:02}.json').read_text())
        d=json.loads(Path(f'data/exhibition/{key}/{v:02}-{n:02}.json').read_text())
        observed=dt.datetime.fromisoformat(d['observed_at'])
        if (p.get('schema_version'),p.get('date'),p.get('venue'),p.get('race'))==(1,day,v,n) and (d.get('schema_version'),d.get('date'),d.get('venue'),d.get('race'),d.get('source'))==(1,day,v,n,'official_pre_race') and dt.datetime.fromisoformat(day+'T00:00:00+09:00')<=observed<deadline and observed<=now and len(d['entries'])==6 and {e['lane'] for e in d['entries']}==set(range(1,7)) and valid_cached_entries(d,p):
            return 'complete' if valid_order(d.get('entry')) else 'times_only'
    except (OSError,ValueError,KeyError,TypeError,AttributeError):pass
    return 'missed' if now>=deadline else 'pending'

def select_targets(rows,day,now,weather=True,include_original=True):
    selected={}
    nearest={}
    for row in rows:
        if row['status']=='cancelled':continue
        deadline=dt.datetime.fromisoformat(day+'T'+row['deadline']+':00+09:00')
        remaining=(deadline-now).total_seconds()
        if remaining<=0:continue
        v,n=row['venue'],row['race']
        if v not in nearest or deadline<nearest[v][0]:nearest[v]=(deadline,row)
        if remaining<=1200 and exhibition_status(row,day,now)!='complete':selected[v,n]=row
        elif include_original and remaining<=1200 and v in (12,13,18) and original_pending(row,day):selected[v,n]=row
    if weather:
        for _,row in nearest.values():selected.setdefault((row['venue'],row['race']),row)
    return sorted(selected.values(),key=lambda r:(r['deadline'],r['venue'],r['race']))


def lap_complete(candidate):
    """All six valid lap times are sufficient for currently supported scoring."""
    rows=candidate.get("rows",[])
    return (len(rows)==6 and {r.get("boat") for r in rows}==set(range(1,7))
            and all(type(r.get("lap_time")) in (int,float) and 0<r["lap_time"]<float("inf") for r in rows))


def original_pending(row,day):
    if row["venue"] not in (12,13,18):return False
    try:
        d=json.loads(Path(f'data/exhibition/{day.replace("-","")}/{row["venue"]:02}-{row["race"]:02}.json').read_text())
        c=d.get("original_exhibition_candidate",{})
        return not lap_complete(c)
    except (OSError,ValueError,TypeError):return True

def save_changed_snapshot(dest, payload, indent=None):
    """Preserve the verified observation when only its top-level timestamp changes."""
    try:
        previous=json.loads(dest.read_text())
        old_stamp=dt.datetime.fromisoformat(previous["observed_at"])
        new_stamp=dt.datetime.fromisoformat(payload["observed_at"])
        if (old_stamp.date()==new_stamp.date() and old_stamp<=new_stamp
                and {k:v for k,v in previous.items() if k!="observed_at"} ==
                    {k:v for k,v in payload.items() if k!="observed_at"}):
            return False
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        pass
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=indent)+"\n")
    tmp.replace(dest)
    return True

def withdrawal_evidence(program,deadline=None,timeout=5):
    """Read explicit official markers only, with bounded request and race identity."""
    from official_zero_odds_v2 import parse_zero, confirmed_withdrawals
    if deadline is not None and dt.datetime.now(JST)>=deadline:
        return None
    day,v,n=program["date"],program["venue"],program["race"]
    url=f'https://www.boatrace.jp/owpc/pc/race/odds3t?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    try:
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabWeather/1.0"}),timeout=timeout) as res:
            if res.geturl()!=url:raise ValueError("redirect")
            html=res.read(2000001)
        if len(html)>2000000:raise ValueError("large response")
        observed=dt.datetime.now(JST)
        if deadline is not None and observed>=deadline:return None
        verify_race_identity(html,program)
        values={}
        parse_zero(html.decode("utf-8"),"odds3t",values)
        lanes=confirmed_withdrawals(values["trifecta"])
        if not lanes:return None
        return dict(lanes=lanes,source_url=url,observed_at=observed.isoformat(),
                    source="official_pre_race" if deadline is not None else "official_post_deadline")
    except HTTPError as exc:
        print("Withdrawal evidence HTTP status",v,n,exc.code,"access refused" if exc.code in (401,403,429) else "source unavailable",flush=True)
        return None
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("Withdrawal evidence unavailable",v,n,str(exc),flush=True)
        return None

def save_partial(day,v,n,url,observed,entries,source,entry=None,withdrawal=None):
    """Preserve measurement provenance and independent confirmed withdrawal evidence."""
    count=sum(e["exhibition_time"] is not None for e in entries)
    if not 0<count<6:return
    key=day.replace("-","")
    dest=Path(f"data/exhibition-partial/{key}/{v:02}-{n:02}.json")
    dest.parent.mkdir(parents=True,exist_ok=True)
    payload=dict(schema_version=1,date=day,venue=v,race=n,source=source,source_url=url,observed_at=observed.isoformat(),entries=entries,entry=entry if entry is not None else dict(status="unverified",order=None,slow_count=None))
    old=None
    try:
        candidate=json.loads(dest.read_text())
        if (candidate.get("date"),candidate.get("venue"),candidate.get("race"))==(day,v,n):
            old_count=sum(e["exhibition_time"] is not None for e in candidate["entries"])
            old_stamp=dt.datetime.fromisoformat(candidate["observed_at"])
            old=candidate
            if old_count>count or old_stamp>observed or (old_count==count and candidate.get("source")=="official_pre_race" and source=="official_post_deadline"):
                payload=dict(candidate)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):pass
    # Evidence carries its own source and timestamp, independently of the
    # selected exhibition snapshot. Failed requests never erase it.
    def checked(evidence):
        try:
            lanes=evidence["lanes"]
            stamp=dt.datetime.fromisoformat(evidence["observed_at"])
            expected=f'https://www.boatrace.jp/owpc/pc/race/odds3t?hd={key}&jcd={v:02d}&rno={n}'
            if (evidence["source_url"]==expected and evidence["source"] in ("official_pre_race","official_post_deadline")
                and stamp.utcoffset() is not None and stamp>=dt.datetime.fromisoformat(day+"T00:00:00+09:00")
                and stamp<=dt.datetime.now(JST) and isinstance(lanes,list) and 1<=len(lanes)<=3
                and all(type(lane) is int and 1<=lane<=6 for lane in lanes) and len(set(lanes))==len(lanes)):
                return stamp,evidence
        except (ValueError,KeyError,TypeError,AttributeError):pass
        return None
    candidates=[x for x in (checked(old.get("withdrawal")) if old else None,checked(withdrawal)) if x is not None]
    payload.pop("withdrawal",None)
    if candidates:
        payload["withdrawal"]=max(candidates,key=lambda x:x[0])[1]
    if save_changed_snapshot(dest,payload):
        print("Partial exhibition saved",v,n,count,flush=True)

def save_equipment(day,v,n,url,observed,entries,source="official_pre_race"):
    fields=("lane","registration","motor_number","parts_replaced","new_propeller")
    rows=[{k:e.get(k) for k in fields} for e in entries]
    if not any(e["parts_replaced"] is not None or e["new_propeller"] is not None for e in rows):
        print("Equipment columns unavailable",v,n,flush=True)
        return
    dest=Path(f"data/exhibition-equipment/{day.replace('-','')}/{v:02}-{n:02}.json")
    dest.parent.mkdir(parents=True,exist_ok=True)
    payload=dict(schema_version=1,date=day,venue=v,race=n,source=source,source_url=url,observed_at=observed.isoformat(),entries=rows)
    if save_changed_snapshot(dest,payload):
        print("Equipment saved",v,n,flush=True)

def collect(row,day,include_original=True):
    if row["status"]=="cancelled":return row
    v,n=row["venue"],row["race"]
    url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    try:
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabWeather/1.0"}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError("redirect")
            html=res.read(2000001)
        if len(html)>2000000:raise ValueError("large response")
        verify_race_identity(html,dict(date=day,venue=v,race=n))
        try:
            now=dt.datetime.now(JST)
            deadline=dt.datetime.fromisoformat(day+"T"+row["deadline"]+":00+09:00")
            program_path=Path(f"data/programs/{day.replace('-','')}/{v:02}-{n:02}.json")
            if now<deadline and (deadline-now).total_seconds()<=1200 and program_path.exists():
                p=json.loads(program_path.read_text())
                if (p.get("schema_version"),p.get("date"),p.get("venue"),p.get("race"))!=(1,day,v,n):
                    raise ValueError("program identity")
                equipment_rows=parse(html,p,equipment_only=True)
                if dt.datetime.now(JST)>=deadline:raise ValueError("deadline passed")
                save_equipment(day,v,n,url,now,equipment_rows)
                entries=parse(html,p,allow_partial=True)
                if dt.datetime.now(JST)>=deadline:raise ValueError("deadline passed")
                if any(e["exhibition_time"] is None for e in entries):
                    save_partial(day,v,n,url,now,entries,"official_pre_race",parse_start_order(html,allow_partial=True))
                    evidence=withdrawal_evidence(p,deadline)
                    if evidence is not None:
                        save_partial(day,v,n,url,now,entries,"official_pre_race",parse_start_order(html,allow_partial=True),evidence)
                    raise ValueError("partial exhibition; complete snapshot unavailable")
                dest=Path(f"data/exhibition/{day.replace('-','')}/{v:02}-{n:02}.json")
                dest.parent.mkdir(parents=True,exist_ok=True)
                out=dict(schema_version=1,date=day,venue=v,race=n,source="official_pre_race",source_url=url,observed_at=now.isoformat(),entries=entries,entry=parse_start_order(html))
                if dest.exists():
                    try:
                        previous=json.loads(dest.read_text())
                        if exhibition_status(row,day,now)=="complete" and not valid_order(out["entry"]):
                            out["entry"]=previous["entry"]
                        if previous.get("original_exhibition_candidate") and valid_cached_entries(previous,p):
                            out["original_exhibition_candidate"]=previous["original_exhibition_candidate"]
                    except (OSError,ValueError,KeyError,TypeError):pass
                if include_original and v in (12,13,18) and not lap_complete(out.get("original_exhibition_candidate",{})):
                    try:
                        from collect_original_exhibition_preview_v2 import collect as collect_original
                        candidate=collect_original(day,n,v)
                        stamp=dt.datetime.fromisoformat(candidate["collected_at"])
                        if (candidate["date"],candidate["venue"],candidate["race"])==(day,v,n) and now<=stamp<deadline and stamp<=dt.datetime.now(JST):
                            if lap_complete(candidate) or candidate.get("status")=="complete" or "original_exhibition_candidate" not in out:
                                out["original_exhibition_candidate"]=candidate
                    except Exception as exc:print("Original exhibition unavailable",v,n,type(exc).__name__,flush=True)
                if save_changed_snapshot(dest,out,indent=2):
                    print("Exhibition saved",v,n,flush=True)
        except Exception as e:print("Exhibition unavailable",v,n,type(e).__name__,str(e),flush=True)
        w=parse_weather(html.decode("utf-8"))
        if w and 1<=w["observation_race"]<=n and w["observation_race"]>=row.get("water_weather",{}).get("observation_race",0):
            row["water_weather"]=dict(w,date=day,venue=v,requested_race=n,collected_at=dt.datetime.now(JST).isoformat())
        else:print("Weather unavailable",v,n,"no verified observation in beforeinfo",flush=True)
    except Exception as e:print(v,n,type(e).__name__,flush=True)
    finally:time.sleep(1)
    return row

def collect_result_weather(row,day):
    """Fallback to the latest completed race's explicitly identified result weather."""
    v,n=row["venue"],row["race"]
    key=day.replace("-","")
    url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?hd={key}&jcd={v:02d}&rno={n}"
    try:
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabWeather/1.0"}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError("redirect")
            html=res.read(2000001)
        if len(html)>2000000:raise ValueError("large response")
        # Result pages link to the same race's program and beforeinfo, rather than themselves.
        from bs4 import BeautifulSoup
        from urllib.parse import urlparse,parse_qs
        soup=BeautifulSoup(html,"html.parser")
        expected={"hd":[key],"jcd":[f"{v:02d}"],"rno":[str(n)]}
        for endpoint in ("racelist","beforeinfo"):
            links=[parse_qs(urlparse(a["href"]).query) for a in soup.select(".tab3 a[href]") if urlparse(a["href"]).path=="/owpc/pc/race/"+endpoint]
            if len(links)!=1 or any(links[0].get(k)!=val for k,val in expected.items()):raise ValueError("result identity mismatch")
        w=parse_weather(html.decode("utf-8"),result_race=n)
        if w is None:raise ValueError("result weather unavailable")
        row["water_weather"]=dict(w,date=day,venue=v,requested_race=n,collected_at=dt.datetime.now(JST).isoformat())
        print("Result weather saved",v,n,flush=True)
    except Exception as exc:print("Result weather unavailable",v,n,str(exc),flush=True)
    finally:time.sleep(1)

def fill_weather_from_prior(rows,day,now):
    """Use last known observation only for upcoming races; keep its actual race and timestamp."""
    for v in range(1,25):
        group=[r for r in rows if r["venue"]==v and r["status"]!="cancelled"]
        known=[r["water_weather"] for r in group if r.get("water_weather")]
        for r in group:
            if dt.datetime.fromisoformat(day+"T"+r["deadline"]+":00+09:00")<=now:continue
            candidates=[w for w in known if w.get("date")==day and w.get("venue")==v and 1<=w.get("observation_race",0)<=r["race"]]
            if candidates:
                latest=max(candidates,key=lambda w:(w["observation_race"],w["collected_at"]))
                r["water_weather"]=dict(latest,requested_race=r["race"])

def recover_missed(row,day):
    """Store post-deadline observations separately, never as pre-race evidence."""
    v,n=row['venue'],row['race']
    key=day.replace('-','')
    dest=Path(f'data/exhibition-recovered/{key}/{v:02}-{n:02}.json')
    if dest.exists():return
    try:
        p=json.loads(Path(f'data/programs/{key}/{v:02}-{n:02}.json').read_text())
        if (p.get('schema_version'),p.get('date'),p.get('venue'),p.get('race'))!=(1,day,v,n):raise ValueError('program identity')
        url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={key}&jcd={v:02d}&rno={n}'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabWeather/1.0'}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError('redirect')
            html=res.read(2000001)
        if len(html)>2000000:raise ValueError('large response')
        verify_race_identity(html,p)
        entries=parse(html,p,allow_partial=True)
        if any(e["exhibition_time"] is None for e in entries):
            observed=dt.datetime.now(JST)
            save_partial(day,v,n,url,observed,entries,"official_post_deadline",parse_start_order(html,allow_partial=True))
            evidence=withdrawal_evidence(p,timeout=20)
            if evidence is not None:
                save_partial(day,v,n,url,observed,entries,"official_post_deadline",parse_start_order(html,allow_partial=True),evidence)
            return
        entry=parse_start_order(html)
        if not valid_order(entry):raise ValueError('entry unverified')
        observed=dt.datetime.now(JST)
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(schema_version=1,date=day,venue=v,race=n,source='official_post_deadline',source_url=url,observed_at=observed.isoformat(),entries=entries,entry=entry),ensure_ascii=False)+'\n')
        tmp.replace(dest)
        print('Exhibition recovered',v,n,flush=True)
    except Exception as exc:print('Recovery unavailable',v,n,str(exc),flush=True)
    finally:time.sleep(1)

def venue_coverage(rows,day,now,schedule_status):
    counts={s:0 for s in ("complete","times_only","pending","missed","cancelled")}
    races={}
    for row in rows:
        status=exhibition_status(row,day,now)
        counts[status]+=1
        races[str(row["race"])]=status
    return dict(schedule_status=schedule_status,**counts,races=races)

def schedule_rows(d):
    rows=[]
    for k,v in d["venues"].items():
        if v.get("status")!="parsed" or v.get("cancellation_check_error"):continue
        for n in range(1,13):
            deadline=v.get("races",{}).get(str(n))
            cancelled=n in v.get("cancelled_races",[])
            if cancelled or deadline:rows.append(dict(venue=int(k),race=n,deadline=deadline,status="cancelled" if cancelled else "scheduled"))
    return rows

def withdrawal_complete(row,day,now):
    """Only suppress recovery when official withdrawal explains every missing measurement."""
    import math
    v,n=row["venue"],row["race"]
    key=day.replace("-","")
    try:
        p=json.loads(Path(f"data/programs/{key}/{v:02}-{n:02}.json").read_text())
        d=json.loads(Path(f"data/exhibition-partial/{key}/{v:02}-{n:02}.json").read_text())
        if (p.get("schema_version"),p.get("date"),p.get("venue"),p.get("race"))!=(1,day,v,n):return False
        if (d.get("schema_version"),d.get("date"),d.get("venue"),d.get("race"))!=(1,day,v,n):return False
        if d["source_url"]!=f"https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={key}&jcd={v:02}&rno={n}":return False
        start=dt.datetime.fromisoformat(day+"T00:00:00+09:00")
        cutoff=dt.datetime.fromisoformat(day+"T"+row["deadline"]+":00+09:00")
        stamp=dt.datetime.fromisoformat(d["observed_at"])
        evidence=d["withdrawal"]
        checked=dt.datetime.fromisoformat(evidence["observed_at"])
        if not start<=stamp<=now or not start<=checked<=now:return False
        for src,at in ((d["source"],stamp),(evidence["source"],checked)):
            if src not in ("official_pre_race","official_post_deadline") or (src=="official_pre_race")!=(at<cutoff):return False
        if evidence["source_url"]!=f"https://www.boatrace.jp/owpc/pc/race/odds3t?hd={key}&jcd={v:02}&rno={n}":return False
        roster=lambda entries:{(e["lane"],str(e["registration"]),e["motor_number"]) for e in entries}
        entries=d["entries"]
        if len(entries)!=6 or {e["lane"] for e in entries}!=set(range(1,7)) or roster(entries)!=roster(p["entries"]):return False
        lanes=evidence["lanes"]
        if not isinstance(lanes,list) or not 1<=len(lanes)<=3 or any(type(i) is not int or not 1<=i<=6 for i in lanes) or len(set(lanes))!=len(lanes):return False
        missing={e["lane"] for e in entries if e["exhibition_time"] is None}
        if missing!=set(lanes):return False
        if not all(type(e["exhibition_time"]) in (int,float) and math.isfinite(e["exhibition_time"]) and e["exhibition_time"]>0 for e in entries if e["lane"] not in missing):return False
        entry=d["entry"]
        active=set(range(1,7))-missing
        order=entry["order"]
        st=entry["st_by_lane"]
        import re
        return (entry["status"]=="partial_order" and len(order)==len(active) and set(order)==active
                and set(st)=={str(i) for i in active} and all(isinstance(x,str) and re.fullmatch(r"(?:F|L)?\.\d{2}",x) for x in st.values()))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return False

def recover_and_report(day,d,rows,limit=24):
    key=day.replace("-","")
    now=dt.datetime.now(JST)
    missed=[r for r in rows if exhibition_status(r,day,now)=='missed' or (exhibition_status(r,day,now)=='times_only' and dt.datetime.fromisoformat(day+'T'+r['deadline']+':00+09:00')<=now)]
    # Rotate unresolved candidates by ten-minute slot so persistent failures
    # cannot monopolize the bounded recovery budget across scheduled runs.
    missed.sort(key=lambda r:(r['deadline'],r['venue'],r['race']),reverse=True)
    candidates=[r for r in missed if not Path(f"data/exhibition-recovered/{key}/{r['venue']:02}-{r['race']:02}.json").exists() and not withdrawal_complete(r,day,now)]
    if candidates and limit>0:
        slot=int(now.timestamp())//600
        offset=(slot*limit)%len(candidates)
        candidates=candidates[offset:]+candidates[:offset]
    # Keep live exhibition first; recover only within a bounded extra window.
    # Submit at most four requests concurrently, and never start new work after budget.
    started=time.monotonic()
    attempted=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offset in range(0,min(len(candidates),max(0,limit)),4):
            if time.monotonic()-started>=45:break
            batch=candidates[offset:min(offset+4,limit)]
            list(pool.map(lambda r:recover_missed(r,day),batch))
            attempted+=len(batch)
    print(f"Recovery backlog={len(candidates)} attempted={attempted} elapsed={time.monotonic()-started:.1f}s",flush=True)
    return report_coverage(day,d,rows)

def report_coverage(day,d,rows):
    key=day.replace('-','')
    now=dt.datetime.now(JST)
    coverage={}
    for k in range(1,25):
        v=d["venues"].get(str(k),{})
        status=v.get("status","unverified")
        coverage[str(k)]=venue_coverage([r for r in rows if r["venue"]==k],day,now,status if not v.get("cancellation_check_error") else "unverified")
        c=coverage[str(k)]
        c["unresolved_entry_races"]=[int(n) for n,state in c["races"].items() if state=="times_only" and dt.datetime.fromisoformat(day+"T"+next(r["deadline"] for r in rows if r["venue"]==k and r["race"]==int(n))+":00+09:00")<=now and not Path(f"data/exhibition-recovered/{key}/{k:02}-{int(n):02}.json").is_file()]
        c["unresolved_entry"]=len(c["unresolved_entry_races"])
        c["recovered_races"]=[int(n) for n,state in c["races"].items() if state=="missed" and Path(f"data/exhibition-recovered/{key}/{k:02}-{int(n):02}.json").is_file()]
        c["recovered"]=len(c["recovered_races"])
        # Preserve historical pre-race misses while exposing outstanding gaps.
        c["withdrawal_complete_races"]=[r["race"] for r in rows if r["venue"]==k and c["races"].get(str(r["race"]))=="missed" and r["race"] not in c["recovered_races"] and withdrawal_complete(r,day,now)]
        c["withdrawal_complete"]=len(c["withdrawal_complete_races"])
        c["unresolved_missed_races"]=[int(n) for n,state in c["races"].items() if state=="missed" and int(n) not in c["recovered_races"] and int(n) not in c["withdrawal_complete_races"]]
        c["unresolved_missed"]=len(c["unresolved_missed_races"])
        c["partial_races"]=[int(n) for n,state in c["races"].items() if state in ("missed","pending") and int(n) not in c["recovered_races"] and Path(f"data/exhibition-partial/{key}/{k:02}-{int(n):02}.json").is_file()]
    report=Path(f"data/exhibition-coverage/{key}.json")
    report.parent.mkdir(parents=True,exist_ok=True)
    snapshot=dict(schema_version=1,date=day,observed_at=now.isoformat(),venues=coverage)
    # Keep the published heartbeat bounded; checkpoint timestamps alone must
    # not trigger a Pages build every few seconds.
    unchanged=False
    try:
        previous=json.loads(report.read_text())
        previous_time=dt.datetime.fromisoformat(previous["observed_at"])
        age=(now-previous_time).total_seconds()
        unchanged=(0 <= age < 300 and
                   {k:v for k,v in previous.items() if k!="observed_at"} ==
                   {k:v for k,v in snapshot.items() if k!="observed_at"})
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        pass
    if not unchanged:
        report.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+"\n")
    else:
        print("Coverage unchanged; suppress timestamp-only publication",flush=True)
    print("Exhibition coverage",json.dumps(coverage),flush=True)
    return coverage

class PriorityAI:
    """One bounded worker; the collector alone owns git publication."""
    def __init__(self):
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.future=None

    @staticmethod
    def generate():
        try:
            ai=subprocess.run(['python','scripts/publish_integrated_ai.py','--shared-deadlines-only','--refresh-timeout','1','--budget','45'],timeout=50,check=False)
            if ai.returncode:
                print("AI checkpoint failed; retry at next checkpoint",flush=True)
        except (subprocess.TimeoutExpired,OSError) as exc:
            print("AI checkpoint unavailable; retry at next checkpoint",str(exc),flush=True)

    def start(self):
        if self.future is None or self.future.done():
            if self.future is not None: self.future.result()
            self.future=self.pool.submit(self.generate)

    def finish(self):
        self.pool.shutdown(wait=True)
        if self.future is not None: self.future.result()


def priority_checkpoint(day,d,rows,worker):
    report_coverage(day,d,rows)
    if os.environ.get('RACE_PRIORITY_CHECKPOINT')=='1':
        # Only the collector runs git commands; AI writes atomic JSON snapshots.
        # AI reads atomic local snapshots; do not wait for network publication.
        worker.start()
        subprocess.run(['bash','scripts/publish-race-priority.sh',day],check=True,env={**os.environ,'PRIORITY_ROUTINE_CHECKPOINT':'1'})


def main():
    day=dt.datetime.now(JST).date().isoformat()
    key=day.replace("-","")
    d=json.loads(Path(f"data/deadlines/{key}.json").read_text())
    assert d["date"]==day
    rows=schedule_rows(d)
    assert rows
    # Only query the nearest upcoming race per active venue; preserve prior verified observations.
    now=dt.datetime.now(JST)
    dest=Path(f"data/race-conditions/{key}.json")
    old=json.loads(dest.read_text()) if dest.exists() else {}
    prev={(r["venue"],r["race"]):r for r in old.get("races",[]) if old.get("date")==day}
    for r in rows:
        if r["status"]=="cancelled":continue
        w=prev.get((r["venue"],r["race"]),{}).get("water_weather")
        if w:r["water_weather"]=w
    worker=PriorityAI()
    try:
        collect_rounds(day,d,rows,worker)
    finally:
        worker.finish()
    if os.environ.get('RACE_PRIORITY_CHECKPOINT')=='1':
        subprocess.run(['bash','scripts/publish-race-priority.sh',day],check=True)
    finish_conditions(day,d,rows,dest)


def collect_rounds(day,d,rows,worker):
    # Bounded thirty-second retry rounds within the scheduled job; never backdate data.
    start=time.monotonic()
    for round_no in range(8):
        now=dt.datetime.now(JST)
        targets=select_targets(rows,day,now,weather=False,include_original=False)
        targets=[r for r in targets if not withdrawal_complete(r,day,now)]
        print("Exhibition targets",round_no,len(targets),[(r["venue"],r["race"],r["deadline"]) for r in targets],flush=True)
        with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(lambda r:collect(r,day,include_original=False),targets))
        priority_checkpoint(day,d,rows,worker)
        # Do not hold the single writer for idle rounds when no incomplete
        # exhibition can enter its observation window before the final round.
        horizon=now+dt.timedelta(seconds=max(0,210-(time.monotonic()-start)))
        if not targets and not select_targets(rows,day,horizon,weather=False,include_original=False):break
        if round_no<7:
            remaining=start+(round_no+1)*30-time.monotonic()
            if remaining>0:time.sleep(remaining)
    # Only after live exhibition snapshots have been published: weather and extra venue measurements.
    now=dt.datetime.now(JST)
    targets=select_targets(rows,day,now,weather=True)
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda r:collect(r,day),targets))
    priority_checkpoint(day,d,rows,worker)
    

def result_weather_targets(rows,day,now):
    """Refresh every completed race without its own verified observation."""
    candidates=[]
    for row in rows:
        if row["status"]=="cancelled":continue
        cutoff=dt.datetime.fromisoformat(day+"T"+row["deadline"]+":00+09:00")
        if now<cutoff+dt.timedelta(minutes=5):continue
        if row.get("water_weather",{}).get("observation_race")!=row["race"]:
            candidates.append(row)
    candidates.sort(key=lambda r:(r["deadline"],r["venue"],r["race"]))
    if candidates:
        offset=(int(now.timestamp())//600*12)%len(candidates)
        candidates=candidates[offset:]+candidates[:offset]
    return candidates

def recover_result_weather(rows,day,now,limit=12,budget=35):
    targets=result_weather_targets(rows,day,now)
    started=time.monotonic()
    attempted=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offset in range(0,min(len(targets),limit),4):
            if time.monotonic()-started>=budget:break
            batch=targets[offset:min(offset+4,limit)]
            list(pool.map(lambda r:collect_result_weather(r,day),batch))
            attempted+=len(batch)
    print(f"Weather recovery backlog={len(targets)} attempted={attempted}",flush=True)

def finish_conditions(day,d,rows,dest):
    # Save today's verified recovered snapshots before slower optional weather/tides.
    coverage=recover_and_report(day,d,rows)
    # Prioritize today's outstanding races over yesterday's historical gaps.
    today_unresolved=any(v['unresolved_missed'] or v.get('unresolved_entry',0) for v in coverage.values())
    if os.environ.get('RACE_PRIORITY_CHECKPOINT')=='1':
        subprocess.run(['bash','scripts/publish-race-priority.sh',day],check=True)
    now=dt.datetime.now(JST)
    recover_result_weather(rows,day,now)
    fill_weather_from_prior(rows,day,now)
    yesterday=(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat()
    previous=Path(f"data/deadlines/{yesterday.replace('-','')}.json")
    if previous.is_file() and not today_unresolved:
        try:
            past=json.loads(previous.read_text())
            if past.get("date")==yesterday:
                recover_and_report(yesterday,past,schedule_rows(past),limit=8)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            print("Previous day recovery unavailable",str(exc),flush=True)
    # Persist verified weather before optional tide enrichment, so a failed source cannot erase it.
    out=dict(schema_version=1,date=day,races=rows)
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        out=attach_tides(out)
    except Exception as exc:
        print("Reference tide unavailable",type(exc).__name__,str(exc),flush=True)
    try:
        out=attach_official(out)
    except Exception as exc:
        print("Official tide unavailable",type(exc).__name__,str(exc),flush=True)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(dest)
    print("weather",sum("water_weather" in r for r in rows),"tide",sum("tide_context" in r for r in rows))
if __name__=="__main__":main()
