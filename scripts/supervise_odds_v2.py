"""Bounded development supervisor; separate workers, single staging publisher."""
import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
JST=ZoneInfo('Asia/Tokyo')

def commands(day,destination):
    py=sys.executable
    return {
        'deadline': [py,'scripts/collect_deadlines.py','--date',day,'--max-age-seconds','120'],
        'priority': [py,'scripts/run_odds_delivery_v2.py','--date',day,'--destination',str(destination),'--independent-deadlines'],
        'background': [py,'scripts/collect_odds_v2_all.py','--date',day,'--lane','background','--workers','1','--max-targets','1'],
        'supplement': [py,'scripts/run_supplement_batch_v2.py','--date',day,'--execute','--limit','1'],
    }

class Supervisor:
    intervals={'deadline':120,'priority':30,'background':60,'supplement':90}
    timeouts={'deadline':150,'priority':30,'background':90,'supplement':125}
    def __init__(self,cmds,spawn,cache_ok):
        self.cmds=cmds
        self.spawn=spawn
        self.cache_ok=cache_ok
        self.active={}
        self.due={k:0 for k in cmds}
        self.events=[]
    def tick(self,now):
        for k,(p,started) in list(self.active.items()):
            rc=p.poll()
            if rc is None and now-started>=self.timeouts[k]:
                p.kill()
                p.wait()
                rc=-1
            if rc is not None:
                del self.active[k]
                self.events.append((k,'exit',rc))
        for k in ('deadline','priority','background','supplement'):
            if k in self.active or now<self.due[k]: continue
            if k!='deadline' and not self.cache_ok(): continue
            # Only one lower-priority network worker at a time.
            if k in ('background','supplement') and any(x in self.active for x in ('background','supplement')): continue
            self.active[k]=(self.spawn(self.cmds[k]),now)
            self.due[k]=now+self.intervals[k]
            self.events.append((k,'start',now))
    def close(self):
        for p,_ in self.active.values():
            if p.poll() is None: p.kill()
            p.wait()
        self.active.clear()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--destination',required=True)
    p.add_argument('--seconds',type=int,choices=range(30,601),default=120)
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    dest=Path(a.destination).resolve()
    if dest==ROOT or ROOT in dest.parents: p.error('Use isolated destination')
    day=dt.datetime.now(JST).date().isoformat()
    cmds=commands(day,dest)
    if not a.execute:
        print(json.dumps(cmds))
        return
    import os, signal
    from run_odds_delivery_v2 import validate_deadline_cache
    def cache():
        try:
            validate_deadline_cache(day)
            return True
        except (OSError,ValueError,KeyError,TypeError,RuntimeError): return False
    class Worker:
        def __init__(self,cmd):
            self.p=subprocess.Popen(cmd,cwd=ROOT,start_new_session=True)
        def poll(self): return self.p.poll()
        def kill(self):
            try: os.killpg(self.p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        def wait(self): return self.p.wait()
    s=Supervisor(cmds,Worker,cache)
    start=time.monotonic()
    try:
        while time.monotonic()-start<a.seconds and dt.datetime.now(JST).date().isoformat()==day:
            s.tick(time.monotonic()-start)
            time.sleep(0.5)
    finally:
        s.close()
        print(json.dumps(s.events),flush=True)

if __name__=='__main__': main()
