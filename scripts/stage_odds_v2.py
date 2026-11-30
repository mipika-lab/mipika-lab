"""Stage browser-readable V2 snapshots atomically; no remote deployment."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import tempfile
from collect_odds_supplement_v2 import compose

def publish(source, destination, day):
    date=dt.date.fromisoformat(day)
    key=date.strftime('%Y%m%d')
    source=Path(source)
    destination=Path(destination)
    if source.resolve()==destination.resolve():
        raise ValueError('Source and destination must differ')
    count=0
    def write(relative, data):
        target=destination/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=target.parent,delete=False) as f:
            temp=Path(f.name)
            try:
                json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
                f.flush()
                os.fsync(f.fileno())
                f.close()
                os.replace(temp,target)
            finally:
                temp.unlink(missing_ok=True)
    for p in sorted((source/'odds_v2'/key).glob('*.json')):
        if not re.fullmatch(r'(0[1-9]|1[0-9]|2[0-4])-(0[1-9]|1[0-2])\.json',p.name):
            continue
        d=json.loads(p.read_text())
        venue,race=map(int,p.stem.split('-'))
        if (d.get('schema_version'),d.get('date'),d.get('venue'),d.get('race'))!=(1,day,venue,race):
            raise ValueError('Snapshot identity mismatch: '+p.name)
        stamp=dt.datetime.fromisoformat(d['checked_at'])
        if stamp.utcoffset() is None or not isinstance(d.get('odds'),dict):
            raise ValueError('Invalid snapshot: '+p.name)
        relative=Path('odds_v2')/key/p.name
        old=destination/relative
        if old.exists() and dt.datetime.fromisoformat(json.loads(old.read_text())['checked_at'])>stamp:
            continue
        d=compose(d,source/'odds_supplement_v2'/key/p.name)
        write(relative,{k:d[k] for k in ('schema_version','date','venue','race','checked_at','is_fixed','odds','diagnostics','official_supplement','supplement_errors') if k in d})
        count+=1
    deadline=source/'deadlines'/(key+'.json')
    if deadline.exists():
        d=json.loads(deadline.read_text())
        stamp=dt.datetime.fromisoformat(d['collected_at'])
        if d.get('date')!=day or not isinstance(d.get('venues'),dict) or stamp.utcoffset() is None:
            raise ValueError('Invalid deadline snapshot')
        relative=Path('deadlines')/(key+'.json')
        old=destination/relative
        if not old.exists() or dt.datetime.fromisoformat(json.loads(old.read_text())['collected_at'])<=stamp:
            write(relative,d)
    return count

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',default='data')
    p.add_argument('--destination',required=True)
    p.add_argument('--date',required=True)
    a=p.parse_args()
    print('Staged odds snapshots:',publish(a.source,a.destination,a.date))
