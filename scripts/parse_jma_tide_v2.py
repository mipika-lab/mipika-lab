"""Parse JMA fixed-width predicted hourly tides and extrema (JST, cm)."""
import datetime as dt
import re

def parse_day(text,day,station):
    date=dt.date.fromisoformat(day)
    if not re.fullmatch(r'[A-Z0-9]{2}',station): raise ValueError('Invalid station')
    key=date.strftime('%y%m%d')
    matches=[s for s in text.splitlines() if len(s)>=80 and s[78:80]==station and ''.join(f'{int(s[i:i+2]):02d}' for i in (72,74,76))==key]
    if len(matches)!=1: raise ValueError('Missing or duplicate date/station')
    s=matches[0]
    if len(s)!=136: raise ValueError('Unexpected JMA row length')
    points=[dict(at=f'{day}T{i:02d}:00:00+09:00',height_cm=int(s[i*3:i*3+3])) for i in range(24)]
    extrema=[]
    for offset,kind in ((80,'high'),(108,'low')):
        for i in range(offset,offset+28,7):
            clock=s[i:i+4];height=int(s[i+4:i+7])
            if clock=='9999' and height==999:continue
            if clock=='9999' or height==999:raise ValueError('Invalid missing marker')
            t=dt.time(int(clock[:2]),int(clock[2:]))
            extrema.append(dict(kind=kind,at=f'{day}T{t:%H:%M}:00+09:00',height_cm=height))
    return dict(date=day,station=station,kind='prediction',datum='JMA tide table datum',samples=points,extrema=sorted(extrema,key=lambda x:x['at']))
