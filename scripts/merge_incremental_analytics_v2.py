"""Merge analysis aggregates only against an exact before/after history delta."""
from copy import deepcopy
from extract_analysis_targets_v2 import extract
from merge_reviewed_races_v2 import key
from build_field_analysis_v2 import build
from build_weather_condition_stats_v2 import summarize

def combine_counts(a,b):
    out=deepcopy(a)
    for k,v in b.items():
        if isinstance(v,dict):out[k]=combine_counts(out.get(k,{}),v)
        elif type(v) is int:out[k]=out.get(k,0)+v
        else:raise ValueError('Non-count value')
    return out

def merge_field(old,new):
    out=deepcopy(old)
    if set(old['race_fields']) & set(new['race_fields']):raise ValueError('Duplicate field identity')
    out['race_fields'].update(new['race_fields'])
    for category in ('all','women','mixed','unknown'):
        a,b=out[category],new[category]
        a['total']+=b['total']
        for c in range(1,7):
            g=a['courses'][str(c)];h=b['courses'][c]
            for k in ('starts','wins','losses','special','normal_starts'):g[k]+=h[k]
            for k in ('winner_courses','methods','win_methods','loss_by_course_method'):g[k]=combine_counts(g[k],h[k])
            pct=lambda n,d:round(100*n/d,2) if d else None
            g['winner_share_pct']={k:pct(v,g['losses']) for k,v in g['winner_courses'].items()}
            g['win_method_pct']={k:pct(v,g['normal_starts']) for k,v in g['win_methods'].items()}
            g['loss_method_pct']={k:pct(v,g['normal_starts']) for k,v in g['methods'].items()}
            g['loss_by_course_method_pct']={c:{m:pct(n,g['normal_starts']) for m,n in v.items()} for c,v in g['loss_by_course_method'].items()}
        if sum(x['starts'] for x in a['courses'].values())!=a['total']:raise ValueError('Field aggregate mismatch')
    if sum(out[k]['total'] for k in ('women','mixed','unknown'))!=out['all']['total']:raise ValueError('Field partition mismatch')
    return out

def merge_weather(old,observations):
    if not all(r.get('verified') is True and r.get('weather_observation_verified') is True for r in observations):raise ValueError('Unverified weather')
    groups={}
    for g in old['groups']+summarize(observations):
        k=(g['dimension'],g['label'])
        a=groups.setdefault(k,dict(dimension=k[0],label=k[1],starts=0,wins=0,finish_sum=0))
        for f in ('starts','wins','finish_sum'):a[f]+=g[f]
    for a in groups.values():
        a.update(mean_finish=round(a['finish_sum']/a['starts'],2),win_pct=round(100*a['wins']/a['starts'],2),small_sample=a['starts']<10)
    total=old['normal_total']+len(observations)
    if sum(g['starts'] for g in groups.values() if g['dimension']=='wind_speed')!=total:raise ValueError('Weather coverage mismatch')
    return dict(old,normal_total=total,groups=[v for k,v in sorted(groups.items())])

def prepare(before,after,verified,registry,old_field,old_weather,observations):
    a,b=extract(before),extract(after)
    if a['unresolved'] or b['unresolved']:raise ValueError('Unresolved history')
    prior={key(r):r for r in a['races']};later={key(r):r for r in b['races']}
    if any(later.get(k)!=v for k,v in prior.items()):raise ValueError('History changed')
    delta=set(later)-set(prior)
    old_keys={f'{d}:{v}:{n}' for d,v,n in prior}
    if set(old_field['race_fields'])!=old_keys or old_field['all']['total']!=len(prior):raise ValueError('Field baseline mismatch')
    normal=lambda r:str(r['finish']) in ('1','2','3','4','5','6')
    if old_weather['normal_total']!=sum(normal(r) for r in prior.values()):raise ValueError('Weather baseline mismatch')
    rows={key(r):r for r in verified}
    if len(rows)!=len(verified) or set(rows)!=delta:raise ValueError('Verified delta mismatch')
    for k,r in rows.items():
        if r.get('official_verified') is not True or r['course']!=later[k]['course'] or str(r['finish'])!=later[k]['finish']:raise ValueError('Unverified delta')
    obs={key(r):r for r in observations}
    if len(obs)!=len(observations) or set(obs)!={k for k,r in rows.items() if normal(r)} or any(str(r['finish'])!=str(rows[k]['finish']) for k,r in obs.items()):raise ValueError('Weather delta mismatch')
    fields=merge_field(old_field,build({'races':verified},registry))
    weather=merge_weather(old_weather,observations)
    if fields['all']['total']!=len(later) or weather['normal_total']!=sum(normal(r) for r in later.values()):raise ValueError('Final totals mismatch')
    return {'field-analysis-v2.json':fields,'winner-course-analysis-v2.json':fields['all'],'weather-condition-analysis-v2.json':weather}
