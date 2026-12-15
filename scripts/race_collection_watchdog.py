"""Recover missing collection runs from an independent qualification trigger."""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.request import Request,urlopen

JST=dt.timezone(dt.timedelta(hours=9))
ACTIVE={"queued","in_progress","waiting","pending","requested"}
EVENTS={"schedule","workflow_dispatch","workflow_run"}
STALE_SECONDS=300
RETRY_SECONDS=300

def stale(now,folder):
    if not dt.time(7)<=now.time()<dt.time(23,30):return False
    try:
        data=json.loads((folder/(now.strftime("%Y%m%d")+".json")).read_text())
        stamp=dt.datetime.fromisoformat(data["observed_at"])
        if data["date"]!=now.date().isoformat() or stamp.utcoffset() is None:return True
        return (now-stamp).total_seconds()>=STALE_SECONDS or stamp>now
    except (OSError,ValueError,KeyError,TypeError):return True

def busy(runs,now):
    for run in runs:
        if run.get("event") not in EVENTS or run.get("head_branch")!="main":continue
        if run.get("status") in ACTIVE:return True
        # Failed or recently completed attempts must not cause a rapid loop.
        try:
            if 0<=(now-dt.datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))).total_seconds()<RETRY_SECONDS:return True
        except (KeyError,ValueError,TypeError):continue
    return False

def live_jobs(run,jobs):
    """Only block recovery for a real or not-yet-decided live lane."""
    if run.get("head_branch")!="main":return []
    title=run.get("display_title","")
    if title.startswith("Unified pilot /") or title.startswith("Unified plan /"):return []
    collectors=[j for j in jobs if j["name"]=="live_races / collect"]
    if collectors:
        return [{**run,"status":j["status"],"created_at":j.get("started_at") or run["created_at"]} for j in collectors if j.get("conclusion")!="skipped"]
    if run.get("status") not in ACTIVE:return []
    if any(j["name"]=="live_races" and j.get("conclusion")=="skipped" for j in jobs):return []
    if any(j["name"]=="live_races / test" and j.get("conclusion") in ("failure","cancelled") for j in jobs):return []
    if title.startswith(("Unified live / live_races","Unified live / all","Unified scheduled /")):
        return [run]
    return []

def recovery_target(unified):
    if unified:
        return "unified-race-operations.yml", {"mode":"live","scope":"live_races","watchdog":"true"}
    return "race-conditions.yml", {"watchdog":"true"}

def main():
    now=dt.datetime.now(JST)
    if not stale(now,Path("data/exhibition-coverage")):
        print("Coverage current or outside window");return
    repo=os.environ["GITHUB_REPOSITORY"]
    unified=os.getenv("UNIFIED_RECOVERY")=="true"
    workflow,inputs=recovery_target(unified)
    url=f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}"
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    # Query each real collection event separately so a burst of push/PR tests
    # cannot hide an active collector from the first page.
    for event in sorted(EVENTS):
        with urlopen(Request(url+"/runs?branch=main&event="+event+"&per_page=30",headers=headers),timeout=15) as res:
            runs=json.load(res)["workflow_runs"]
        if unified:
            # Only count actual live collection jobs, not unrelated lanes or this watchdog itself.
            live=[]
            for run in runs:
                if run.get("head_branch")!="main" or run.get("display_title","").startswith("Unified pilot /"):continue
                try:
                    recent=(now-dt.datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))).total_seconds()<RETRY_SECONDS
                except (KeyError,ValueError,TypeError):continue
                if not recent and run.get("status") not in ACTIVE:continue
                with urlopen(Request(f"https://api.github.com/repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100",headers=headers),timeout=15) as res:
                    jobs=json.load(res)["jobs"]
                live.extend(live_jobs(run,jobs))
            runs=live
        if busy(runs,now):
            print("Collection already active or recently attempted");return
    body=json.dumps({"ref":"main","inputs":inputs}).encode()
    with urlopen(Request(url+"/dispatches",data=body,headers={**headers,"Content-Type":"application/json"},method="POST"),timeout=15) as res:
        if res.status not in (200,204):raise RuntimeError("Dispatch rejected")
    print("Requested stale race collection recovery")

def pages_recovery():
    """Independent dispatch when data commits made by Actions did not trigger Pages."""
    import subprocess
    repo=os.environ["GITHUB_REPOSITORY"]
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    url=f"https://api.github.com/repos/{repo}/actions/workflows/lightweight-pages-release.yml"
    with urlopen(Request(f"https://api.github.com/repos/{repo}/pages",headers=headers),timeout=15) as res:
        if json.load(res).get("build_type")!="workflow":return
    revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    try:
        with urlopen(Request(f"https://mipika-lab.github.io/mipika-lab/release-revision.txt?t={os.environ.get('GITHUB_RUN_ID','0')}",headers={"Cache-Control":"no-cache"}),timeout=15) as res:
            published=res.read(256).decode().strip()
    except OSError:
        published=""
    if revision==published:
        print("Pages revision current");return
    with urlopen(Request(url+"/runs?branch=main&per_page=30",headers=headers),timeout=15) as res:
        runs=json.load(res)["workflow_runs"]
    if pages_busy(runs,dt.datetime.now(JST)):
        print("Pages release active or recently attempted");return
    with urlopen(Request(url+"/dispatches",data=json.dumps({"ref":"main"}).encode(),headers={**headers,"Content-Type":"application/json"},method="POST"),timeout=15) as res:
        if res.status not in (200,204):raise RuntimeError("Pages dispatch rejected")
    print("Requested unpublished Pages revision recovery")

def pages_busy(runs,now):
    for run in runs:
        if run.get("head_branch")!="main" or run.get("event")=="pull_request":continue
        if run.get("status") in ACTIVE:return True
        if run.get("conclusion")=="skipped":continue
        try:
            if 0<=(now-dt.datetime.fromisoformat(run["updated_at"].replace("Z","+00:00"))).total_seconds()<300:return True
        except (KeyError,ValueError,TypeError):continue
    return False

def supplement_windows(now):
    # Evening program refreshes and final morning recovery; no repeated full builds every two minutes.
    h,m=now.hour,now.minute
    program=next((now.replace(hour=hh,minute=mm,second=0,microsecond=0) for hh,mm in ((23,15),(21,15),(18,15),(6,15)) if (h,m)>=(hh,mm)),None)
    if program and (now-program).total_seconds()>=3600:program=None
    qualification=dt.time(7)<=now.time()<dt.time(23,30)
    return program,qualification

def lane_blocked(runs,now,cutoff=None,retry_seconds=900):
    for run in runs:
        if run.get("head_branch")!="main" or run.get("event") not in EVENTS:continue
        if run.get("status") in ACTIVE:return True
        if run.get("conclusion")=="skipped":continue
        try:
            created=dt.datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))
            updated=dt.datetime.fromisoformat(run.get("updated_at",run["created_at"]).replace("Z","+00:00"))
        except (KeyError,ValueError,TypeError):continue
        if cutoff and run.get("conclusion")=="success" and created>=cutoff:return True
        if 0<=(now-updated).total_seconds()<retry_seconds:return True
    return False

def missing_programs(now,coverage_dir=Path("data/exhibition-coverage"),program_dir=Path("data/programs")):
    """Only use a fresh, parsed official schedule as evidence of missing cards."""
    if not dt.time(7)<=now.time()<dt.time(23,30):return []
    day=now.strftime("%Y%m%d")
    try:
        doc=json.loads((coverage_dir/(day+".json")).read_text())
        stamp=dt.datetime.fromisoformat(doc["observed_at"])
        if doc["date"]!=now.date().isoformat() or not 0<=(now-stamp).total_seconds()<=900:return []
        missing=[]
        for venue,record in doc["venues"].items():
            if not venue.isdigit() or not 1<=int(venue)<=24 or record.get("schedule_status")!="parsed":continue
            for race,status in record.get("races",{}).items():
                if not race.isdigit() or not 1<=int(race)<=12 or status=="cancelled":continue
                name=f"{int(venue):02}-{int(race):02}.json"
                if not (program_dir/day/name).is_file():missing.append(name)
        return sorted(set(missing))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return []

def supplement_recovery():
    # Direct production dispatch is supported by both existing workflows.
    # Keep their own concurrency gates and avoid dispatch while a unified run might use either lane.
    now=dt.datetime.now(JST)
    program,qualification=supplement_windows(now)
    gaps=missing_programs(now)
    if gaps:print('Missing scheduled program cards:',','.join(gaps),flush=True)
    if not program and not qualification and not gaps:return
    repo=os.environ["GITHUB_REPOSITORY"]
    base=f"https://api.github.com/repos/{repo}/actions"
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    def get(url):
        with urlopen(Request(url,headers=headers),timeout=15) as res:return json.load(res)
    unified=get(base+"/workflows/unified-race-operations.yml/runs?branch=main&per_page=30")["workflow_runs"]
    for lane,filename,eligible,cutoff,inputs in (
        ("programs","daily-program-build.yml",bool(program or gaps),None if gaps else program,{"target":"today" if gaps or now.hour<18 else "tomorrow"}),
        ("qualification","qualification-validation.yml",qualification,None,{})):
        if not eligible:continue
        runs=get(base+"/workflows/"+filename+"/runs?branch=main&per_page=30")["workflow_runs"]
        if lane_blocked(runs,now,cutoff):continue
        active=False
        for run in unified:
            if run.get("head_branch")!="main" or run.get("display_title","").startswith(("Unified pilot /","Unified plan /")):continue
            title=run.get("display_title","")
            if not (title.startswith("Unified scheduled /") or title in ("Unified live / all","Unified live / "+lane,"Unified live / supplements")):continue
            if run.get("status") not in ACTIVE:
                try:
                    stamp=dt.datetime.fromisoformat(run["updated_at"].replace("Z","+00:00"))
                    if (now-stamp).total_seconds()>3600:continue
                except (KeyError,ValueError,TypeError):continue
            jobs=get(base+"/runs/"+str(run["id"])+"/jobs?per_page=100")["jobs"]
            related=[j for j in jobs if j["name"].startswith(lane+" /") and j.get("conclusion")!="skipped"]
            if not related and run.get("status") in ACTIVE and not any(j["name"]==lane and j.get("conclusion")=="skipped" for j in jobs):
                active=True;break
            if lane_blocked([{**run,"status":j["status"],"conclusion":j.get("conclusion"),"created_at":j.get("started_at") or run["created_at"],"updated_at":j.get("completed_at") or run.get("updated_at",run["created_at"])} for j in related],now,cutoff):
                active=True;break
        if active:continue
        with urlopen(Request(base+"/workflows/"+filename+"/dispatches",data=json.dumps({"ref":"main","inputs":inputs}).encode(),headers={**headers,"Content-Type":"application/json"},method="POST"),timeout=15) as res:
            if res.status not in (200,204):raise RuntimeError("Supplement dispatch rejected")
        print("Requested independent recovery:",lane,flush=True)

if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--pages"]:pages_recovery()
    elif sys.argv[1:]==["--supplements"]:supplement_recovery()
    else:main()
