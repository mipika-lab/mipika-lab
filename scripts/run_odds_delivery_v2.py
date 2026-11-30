"""Run bounded collection/staging cycles in a development environment."""
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo
from stage_odds_v2 import publish

ROOT=Path(__file__).resolve().parents[1]
JST=ZoneInfo('Asia/Tokyo')

def validate_deadline_cache(day,max_age=480):
    p=ROOT/'data/deadlines'/(day.replace('-','')+'.json')
    d=json.loads(p.read_text())
    age=(dt.datetime.now(JST)-dt.datetime.fromisoformat(d['collected_at'])).total_seconds()
    if d['date']!=day or not 0<=age<max_age or not any(v.get('status')=='parsed' for v in d['venues'].values()):
        raise RuntimeError('Deadline cache invalid or expired; no new collection')
    return age

def cycle(day,destination,refresh_deadlines=True):
    started=time.monotonic()
    if refresh_deadlines:
        subprocess.run([sys.executable,'scripts/collect_deadlines.py','--date',day,'--max-age-seconds','300'],cwd=ROOT,check=True,timeout=120)
    else:
        validate_deadline_cache(day)
    deadline_done=time.monotonic()
    result=subprocess.run([sys.executable,'scripts/collect_odds_v2_all.py','--date',day,'--due-only','--within-minutes','5','--workers','5'],cwd=ROOT,timeout=180)
    if result.returncode:
        raise RuntimeError('Collection failed; publication skipped')
    collection_done=time.monotonic()
    count=publish(ROOT/'data',destination,day)
    return {'date':day,'scope':'primary_odds_within_5_minutes','snapshots':count,'seconds':round(time.monotonic()-started,3),'deadline_seconds':round(deadline_done-started,3),'collection_seconds':round(collection_done-deadline_done,3),'staging_seconds':round(time.monotonic()-collection_done,3)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--destination',required=True)
    p.add_argument('--cycles',type=int,default=1,choices=range(1,22))
    p.add_argument('--date',default=dt.datetime.now(JST).date().isoformat())
    p.add_argument('--independent-deadlines',action='store_true')
    a=p.parse_args()
    destination=Path(a.destination).resolve()
    if destination==ROOT or ROOT in destination.parents:
        p.error('Use an isolated destination outside the repository')
    started=time.monotonic()
    for i in range(a.cycles):
        time.sleep(max(0,started+i*30-time.monotonic()))
        if dt.datetime.now(JST).date().isoformat()!=a.date:
            raise RuntimeError('Date changed or is not today')
        report=cycle(a.date,destination,refresh_deadlines=not a.independent_deadlines)
        report['cycle']=i+1
        report['start_delay']=round(max(0,time.monotonic()-started-i*30-report['seconds']),3)
        print(json.dumps(report),flush=True)
        if report['seconds']>=30:
            raise RuntimeError('Cycle exceeded 30 seconds; stop rather than overlap')

if __name__=='__main__':
    main()
