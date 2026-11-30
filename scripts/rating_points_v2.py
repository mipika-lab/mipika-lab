"""Aggregate explicitly verified rating inputs; unknown evidence never becomes zero."""
from decimal import Decimal, ROUND_HALF_UP
from race_period_stats_v2 import period

def rounded(n,d):
    return str((Decimal(n)/Decimal(d)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) if d else None

def compute(rows, expected_keys=None):
    # A verified subset must not be presented as a complete period.
    coverage=None if expected_keys is None else set(expected_keys)
    groups={}
    seen=set()
    for r in sorted(rows,key=lambda r:(r['date'],r['venue'],r['race'])):
        key=(r['date'],r['venue'],r['race'])
        if key in seen: raise ValueError('Duplicate race')
        seen.add(key)
        start,end=period(r['date'])
        g=groups.setdefault((start,end),dict(starts=0,rating_starts=0,rating_points=0,accident_starts=0,accident_points=0,f_count=0,pending_rating=0,pending_accident=0))
        if r.get('finish') in ('中止','不成立'):continue
        g['starts']+=r.get('finish')!='欠場'
        # Eligibility and official points must come from verified race metadata.
        if r.get('rating_verified') is True and type(r.get('rating_eligible')) is bool and (not r['rating_eligible'] or type(r.get('rating_points')) is int and r['rating_points']>=0):
            if r['rating_eligible']:
                g['rating_starts']+=1
                g['rating_points']+=r['rating_points']
        else:g['pending_rating']+=1
        is_f=r.get('finish')=='F'
        if is_f:g['f_count']+=1
        a=r.get('accident_base_points')
        eligible=r.get('accident_eligible')
        if r.get('accident_verified') is not True or type(eligible) is not bool or type(a) is not int or a<0 or (is_f and type(r.get('is_final')) is not bool):
            g['pending_accident']+=1
            continue
        if eligible:g['accident_starts']+=1
        g['accident_points']+=a
        if is_f and g['f_count']>=2 and r['date']>='2025-05-01':
            g['accident_points']+=20 if r['is_final'] else 10
    if coverage is not None:
        if not seen.issubset(coverage):raise ValueError('Unexpected race identity in rating inputs')
        for day,venue,race in coverage-seen:
            start,end=period(day)
            g=groups.setdefault((start,end),dict(starts=0,rating_starts=0,rating_points=0,accident_starts=0,accident_points=0,f_count=0,pending_rating=0,pending_accident=0))
            g['pending_rating']+=1
            g['pending_accident']+=1
    return [dict(start=str(s),end=str(e),**g,win_rate=rounded(g['rating_points'],g['rating_starts']) if coverage is not None and not g['pending_rating'] else None,accident_rate=rounded(g['accident_points'],g['accident_starts']) if coverage is not None and not g['pending_accident'] else None,confirmed_accident_points=g['accident_points'] if coverage is not None and not g['pending_accident'] else None) for (s,e),g in sorted(groups.items(),reverse=True)]
