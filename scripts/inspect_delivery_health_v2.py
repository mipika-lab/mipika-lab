"""Read-only staged data health and capacity inspection."""
import argparse
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

JST=ZoneInfo('Asia/Tokyo')

def inspect(root,now):
    root=Path(root)
    day=now.date().isoformat()
    key=now.strftime('%Y%m%d')
    report={'date':day,'schedule':'missing','fresh':0,'stale':0,'fixed':0,'invalid':0,'bytes':0,'files':0}
    for p in root.rglob('*'):
        if p.is_file() and not p.is_symlink():
            report['bytes']+=p.stat().st_size
            report['files']+=1
    try:
        d=json.loads((root/'deadlines'/f'{key}.json').read_text())
        age=(now-dt.datetime.fromisoformat(d['collected_at'])).total_seconds()
        report['schedule']='fresh' if d['date']==day and 0<=age<480 and any(v.get('status')=='parsed' for v in d['venues'].values()) else 'invalid_or_stale'
    except (OSError,ValueError,KeyError,TypeError,AttributeError): pass
    for p in (root/'odds_v2'/key).glob('??-??.json'):
        try:
            d=json.loads(p.read_text())
            if (d['date'],d['venue'],d['race'])!=(day,*map(int,p.stem.split('-'))): raise ValueError('identity')
            age=(now-dt.datetime.fromisoformat(d['checked_at'])).total_seconds()
            if age<0: raise ValueError('future timestamp')
            report['fixed' if d['is_fixed'] is True else 'fresh' if age<=30 else 'stale']+=1
        except (OSError,ValueError,KeyError,TypeError,AttributeError): report['invalid']+=1
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    a=p.parse_args()
    print(json.dumps(inspect(a.root,dt.datetime.now(JST)),ensure_ascii=False))
