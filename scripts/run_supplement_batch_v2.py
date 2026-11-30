"""One bounded supplemental pass; dry-run unless explicitly executed."""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo
from odds_worker_plan_v2 import plan

ROOT=Path(__file__).resolve().parents[1]
JST=ZoneInfo('Asia/Tokyo')

def run(day,execute=False,limit=1):
    now=dt.datetime.now(JST)
    if day!=now.date().isoformat(): raise ValueError('Only today may be collected')
    schedule=json.loads((ROOT/'data/deadlines'/f'{now:%Y%m%d}.json').read_text())
    targets=plan(now,schedule,ROOT/'data',limit=limit)
    print(json.dumps({'targets':targets,'execute':execute}),flush=True)
    if not execute: return targets
    for venue,race in targets:
        current=dt.datetime.now(JST)
        latest=json.loads((ROOT/'data/deadlines'/f'{current:%Y%m%d}.json').read_text())
        if (venue,race) not in plan(current,latest,ROOT/'data',limit=288): continue
        subprocess.run([sys.executable,'scripts/collect_odds_supplement_v2.py','--date',day,'--venue',str(venue),'--race',str(race)],cwd=ROOT,check=True,timeout=120)
    return targets

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--date',default=dt.datetime.now(JST).date().isoformat())
    p.add_argument('--limit',type=int,choices=(1,2),default=1)
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    run(a.date,a.execute,a.limit)
