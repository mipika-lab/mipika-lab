"""Recover missing collection runs from an independent qualification trigger."""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.request import Request,urlopen

JST=dt.timezone(dt.timedelta(hours=9))
ACTIVE={"queued","in_progress","waiting","pending","requested"}
EVENTS={"schedule","workflow_dispatch","workflow_run"}

def stale(now,folder):
    if not dt.time(7)<=now.time()<dt.time(23,30):return False
    try:
        data=json.loads((folder/(now.strftime("%Y%m%d")+".json")).read_text())
        stamp=dt.datetime.fromisoformat(data["observed_at"])
        if data["date"]!=now.date().isoformat() or stamp.utcoffset() is None:return True
        return (now-stamp).total_seconds()>1200 or stamp>now
    except (OSError,ValueError,KeyError,TypeError):return True

def busy(runs,now):
    for run in runs:
        if run.get("event") not in EVENTS or run.get("head_branch")!="main":continue
        if run.get("status") in ACTIVE:return True
        # Failed or recently completed attempts must not cause a rapid loop.
        try:
            if 0<=(now-dt.datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))).total_seconds()<600:return True
        except (KeyError,ValueError,TypeError):continue
    return False

def main():
    now=dt.datetime.now(JST)
    if not stale(now,Path("data/exhibition-coverage")):
        print("Coverage current or outside window");return
    repo=os.environ["GITHUB_REPOSITORY"]
    url=f"https://api.github.com/repos/{repo}/actions/workflows/race-conditions.yml"
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    # Query each real collection event separately so a burst of push/PR tests
    # cannot hide an active collector from the first page.
    for event in sorted(EVENTS):
        with urlopen(Request(url+"/runs?branch=main&event="+event+"&per_page=30",headers=headers),timeout=15) as res:
            runs=json.load(res)["workflow_runs"]
        if busy(runs,now):
            print("Collection already active or recently attempted");return
    body=json.dumps({"ref":"main","inputs":{"watchdog":"true"}}).encode()
    with urlopen(Request(url+"/dispatches",data=body,headers={**headers,"Content-Type":"application/json"},method="POST"),timeout=15) as res:
        if res.status not in (200,204):raise RuntimeError("Dispatch rejected")
    print("Requested stale race collection recovery")

if __name__=="__main__":main()
