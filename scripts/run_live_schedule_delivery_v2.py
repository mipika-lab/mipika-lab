"""Bounded development-only refresh of schedule and exhibition snapshots."""
import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from build_live_schedule_v2 import JST

ROOT=Path(__file__).resolve().parents[1]

def refresh(day,destination):
    if dt.datetime.now(JST).date().isoformat()!=day:
        raise ValueError('Date changed')
    started=time.monotonic()
    subprocess.run([sys.executable,str(ROOT/'scripts/collect_live_schedule_v2.py'),'--date',day,'--output',str(destination)],cwd=ROOT,check=True,timeout=90)
    path=destination/'data'/'live_v2'/(day.replace('-','')+'.json')
    d=json.loads(path.read_text(encoding='utf-8'))
    age=(dt.datetime.now(JST)-dt.datetime.fromisoformat(d['collected_at'])).total_seconds()
    if d['date']!=day or d['racer_id']!=5264 or not 0<=age<=120:
        raise ValueError('Invalid refreshed snapshot')
    return dict(date=day,seconds=round(time.monotonic()-started,3),races=len(d['races']),exhibition_complete=sum(r.get('exhibition',{}).get('status')=='complete' for r in d['races']),exhibition_partial=sum(r.get('exhibition',{}).get('status')=='partial' for r in d['races']),source_freshness='unverified')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--destination',required=True,type=Path)
    p.add_argument('--cycles',type=int,choices=range(1,7),default=1)
    p.add_argument('--interval',type=int,choices=(60,120,300),default=120)
    a=p.parse_args()
    dest=a.destination.resolve()
    if dest==ROOT or ROOT in dest.parents: p.error('Use isolated destination outside repository')
    day=dt.datetime.now(JST).date().isoformat()
    start=time.monotonic()
    for i in range(a.cycles):
        time.sleep(max(0,start+i*a.interval-time.monotonic()))
        report=refresh(day,dest)
        print(json.dumps(dict(report,cycle=i+1)),flush=True)
        if report['seconds']>=a.interval: raise RuntimeError('Refresh exceeded interval; stop rather than overlap')

if __name__=='__main__': main()
