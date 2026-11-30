"""Classify reference tide trends, without claiming actual race-water levels."""
import datetime as dt
import math
from zoneinfo import ZoneInfo
JST=ZoneInfo('Asia/Tokyo')

def build_context(day,station,samples,at,kind,datum):
    day=dt.date.fromisoformat(day)
    if kind not in ('prediction','observation') or not station or not datum:
        raise ValueError('Missing tide provenance')
    def stamp(value):
        t=dt.datetime.fromisoformat(value)
        if t.utcoffset() is None:raise ValueError('Timezone required')
        return t.astimezone(JST)
    target=stamp(at)
    if target.date()!=day:raise ValueError('Date mismatch')
    points=[]
    for row in samples:
        t=stamp(row['at']);h=row['height_cm']
        if type(h) not in (int,float) or not math.isfinite(h):raise ValueError('Invalid tide height')
        if points and t<=points[-1][0]:raise ValueError('Unordered or duplicate samples')
        points.append((t,h))
    trend=None;height=None
    for (a,x),(b,y) in zip(points,points[1:]):
        span=(b-a).total_seconds()
        if a<=target<b and span<=3600:
            height=round(x+(y-x)*(target-a).total_seconds()/span,1)
            trend='rising' if y>x else 'falling' if y<x else 'flat'
            break
    return dict(date=day.isoformat(),station=station,kind=kind,datum=datum,at=at,
                reference_height_cm=height,trend=trend,actual_race_water_level=None)
