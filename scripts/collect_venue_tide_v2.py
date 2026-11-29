"""Attach JMA reference predictions to reviewed venue schedules."""
import json
import re
from pathlib import Path
from urllib.request import urlopen
from parse_jma_tide_v2 import parse_day
from build_venue_tide_v2 import venue_tide

ROOT=Path(__file__).resolve().parents[1]

def fetch(day,station):
    if not re.fullmatch(r'[A-Z0-9]{2}',station):raise ValueError('Invalid station')
    url=f'https://www.data.jma.go.jp/kaiyou/data/db/tide/suisan/txt/{day[:4]}/{station}.txt'
    with urlopen(url,timeout=20) as r:
        raw=r.read().decode('ascii')
    return dict(parse_day(raw,day,station),source_url=url)

def attach_tides(snapshot,loader=fetch,registry=None):
    if registry is None:
        registry=json.loads((ROOT/'data/venue-tide-registry-v2.json').read_text(encoding='utf-8'))['venues']
    venues={x['venue']:x for x in registry}
    cache={}
    day=snapshot['date']
    for r in snapshot['races']:
        r.pop('tide_context',None)
        m=venues.get(r['venue'],{})
        if r['status']=='cancelled' or not r.get('deadline') or m.get('reviewed') is not True or m.get('tidal_influence') is not True or not m.get('station'):
            continue
        station=m['station']
        try:
            if station not in cache:
                cache[station]=None
                cache[station]=loader(day,station)
            p=cache[station]
            if not p or p.get('date')!=day:continue
            d=venue_tide(m,p,day+'T'+r['deadline']+':00+09:00')
            if d:
                r['tide_context']=dict(d,source_url=p.get('source_url'))
        except Exception as e:
            print('Reference tide unavailable:',type(e).__name__)
    return snapshot
