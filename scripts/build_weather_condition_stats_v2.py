"""Descriptive statistics for verified race observations; no predictive claims."""
import math
def summarize(records):
    seen=set(); groups={}
    for r in records:
        key=(r['date'],r['venue'],r['race'])
        if key in seen:raise ValueError('Duplicate race')
        seen.add(key)
        if r.get('verified') is not True or type(r.get('finish')) is not int or not 1<=r['finish']<=6:continue
        speed=r.get('wind_speed_mps')
        labels=[]
        if r.get('weather_observation_verified') is True:
            if type(speed) in (int,float) and math.isfinite(speed) and 0<=speed<=60:
                labels.append(('wind_speed','0' if speed==0 else '0–2' if speed<3 else '3–5' if speed<6 else '6+'))
            if r.get('relative_wind') in ('head','tail','from_left','from_right','calm'):
                labels.append(('wind_direction',r['relative_wind']))
        if r.get('tide_reference_verified') is True and r.get('tide_trend') in ('rising','falling','flat'):
            labels.append(('reference_tide',r['tide_trend']))
        for dimension,label in labels:
            g=groups.setdefault((dimension,label),dict(dimension=dimension,label=label,starts=0,wins=0,finish_sum=0))
            g['starts']+=1;g['wins']+=r['finish']==1;g['finish_sum']+=r['finish']
    return [dict(g,mean_finish=round(g['finish_sum']/g['starts'],2),win_pct=round(100*g['wins']/g['starts'],2),small_sample=g['starts']<10) for _,g in sorted(groups.items())]
