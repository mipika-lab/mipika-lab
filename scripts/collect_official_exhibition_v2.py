"""Collect separate official exhibition observations; development only."""
import datetime as dt
from urllib.request import Request,urlopen
from build_live_schedule_v2 import JST
from extract_official_exhibition_v2 import parse
from extract_water_weather_v2 import parse_weather

def collect(day,venue,race):
    day=dt.date.fromisoformat(day).isoformat()
    if type(venue) is not int or not 1<=venue<=24 or type(race) is not int or not 1<=race<=12:
        raise ValueError('Invalid race identity')
    url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day.replace("-","")}&jcd={venue:02d}&rno={race}'
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabExhibition/1.0'}),timeout=15) as res:
        if res.geturl()!=url: raise ValueError('Unexpected redirect')
        html=res.read().decode('utf-8')
    stamp=dt.datetime.now(JST).isoformat()
    weather=None
    try:
        weather=parse_weather(html)
        if weather and not 1<=weather['observation_race']<=race:
            weather=None
    except (ValueError,TypeError,KeyError):
        pass
    if weather:
        weather.update(date=day,venue=venue,requested_race=race,collected_at=stamp,source_url=url)
    raw=parse(html)
    rows=[]
    for r in raw:
        st=r['candidate_st']
        rows.append(dict(boat=r['boat'],course=r['candidate_course'],exhibition_time=r['exhibition_time'],tilt=r['tilt'],start_timing=(-1 if st.startswith('F') else 1)*int(st.replace('F','').replace('.',''))/100,start_timing_source=st,lap_time=None,straight_time=None))
    if {r['boat'] for r in rows}!=set(range(1,7)) or {r['course'] for r in rows}!=set(range(1,7)) or len(rows)!=6: raise ValueError('Incomplete exhibition')
    return dict(date=day,venue=venue,race=race,source='boatrace.jp',source_url=url,collected_at=dt.datetime.now(JST).isoformat(),status='complete',rows=rows,weather=weather)

def attach(snapshot,collector=collect):
    for race in snapshot['races']:
        if race['status']!='scheduled': continue
        try:
            d=collector(snapshot['date'],race['venue'],race['race'])
            if (d['date'],d['venue'],d['race'])!=(snapshot['date'],race['venue'],race['race']): raise ValueError('Observation identity mismatch')
            race['official_exhibition']=d
            race['official_exhibition_status']='observed'
            if d.get('weather'):
                race['water_weather']=d['weather']
            old=race.get('exhibition')
            if old and old.get('status')=='complete':
                keys=('exhibition_time','start_timing','course','tilt')
                ref={r['boat']:r for r in old['rows']}
                race['official_exhibition_differences']=[dict(boat=r['boat'],field=k,official=r[k],archive=ref[r['boat']][k]) for r in d['rows'] for k in keys if r[k]!=ref[r['boat']][k]]
        except Exception as e:
            race['official_exhibition_status']='unavailable'
            print('Official exhibition unavailable:',type(e).__name__)
    return snapshot
