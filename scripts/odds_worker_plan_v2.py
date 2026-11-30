"""Bounded independent worker plan; no hosting or remote publication."""
import datetime as dt
import json
from pathlib import Path
from validate_odds_v2 import classify

def plan(now, schedule, data_root, limit=2):
    day=now.date().isoformat()
    if schedule['date']!=day: raise ValueError('Wrong schedule date')
    age=(now-dt.datetime.fromisoformat(schedule['collected_at'])).total_seconds()
    if not 0<=age<480: raise ValueError('Expired schedule')
    key=day.replace('-','')
    root=Path(data_root)
    candidates=[]
    for v,record in schedule['venues'].items():
        if record.get('status')!='parsed': continue
        for r,value in record.get('races',{}).items():
            if not value: continue
            deadline=dt.datetime.combine(now.date(),dt.time.fromisoformat(value),now.tzinfo)
            if deadline<=now: continue
            venue,race=int(v),int(r)
            if not (1<=venue<=24 and 1<=race<=12): continue
            name=f'{venue:02d}-{race:02d}.json'
            try:
                snapshot=json.loads((root/'odds_v2'/key/name).read_text())
                if (snapshot['date'],snapshot['venue'],snapshot['race'])!=(day,venue,race): continue
                stamp=dt.datetime.fromisoformat(snapshot['checked_at'])
                if not 0<=(now-stamp).total_seconds()<300: continue
                if snapshot.get('is_fixed') is not False or not any(classify(snapshot)['missing'].values()): continue
                side=root/'odds_supplement_v2'/key/name
                try:
                    old=json.loads(side.read_text())
                    if old['original']['checked_at']==snapshot['checked_at']: continue
                except (OSError,ValueError,KeyError,TypeError): pass
                candidates.append((deadline,venue,race))
            except (OSError,ValueError,KeyError,TypeError): continue
    return [(v,r) for _,v,r in sorted(candidates)[:limit]]
