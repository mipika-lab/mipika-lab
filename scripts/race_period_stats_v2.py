"""Period boundaries and registered-race statistics. Not official rating figures."""
from datetime import date
from decimal import Decimal

def period(day):
    d=date.fromisoformat(day) if isinstance(day,str) else day
    if d.month>=11: return (date(d.year,11,1),date(d.year+1,4,30))
    if d.month>=5: return (date(d.year,5,1),date(d.year,10,31))
    return (date(d.year-1,11,1),date(d.year,4,30))

def summarize(rows):
    active=[r for r in rows if str(r['finish']) not in ('中止','不成立','欠場')]
    valid=[Decimal(str(r['st'])) for r in active if str(r['finish'])!='F' and r.get('st') is not None and not str(r['st']).upper().startswith('F')]
    n=len(active)
    return dict(starts=n,wins=sum(str(r['finish'])=='1' for r in active),top2=sum(str(r['finish']) in ('1','2') for r in active),top3=sum(str(r['finish']) in ('1','2','3') for r in active),f_count=sum(str(r['finish'])=='F' for r in active),valid_st=len(valid),average_st=float(sum(valid)/len(valid)) if valid else None)

def group(rows):
    seen=set()
    groups={}
    for r in rows:
        key=(r['date'],r['venue'],r['race'])
        if key in seen: raise ValueError('Duplicate race')
        seen.add(key)
        start,end=period(r['date'])
        groups.setdefault((start,end),[]).append(r)
    return [dict(start=str(s),end=str(e),**summarize(v)) for (s,e),v in sorted(groups.items(),reverse=True)]
