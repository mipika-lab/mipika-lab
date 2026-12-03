"""Validate venue-specific exhibition measurements without inferring missing values."""
import datetime as dt
import math

# Only documented metrics; collection adapters require separate verification.
VENUE_METRICS={12:('lap_time','turn_time'),13:('lap_time','turn_time'),18:('lap_time','turn_time')}
# Venue 18 is supported by the schema; its collector must still pass secure-source validation.

def build_original_exhibition(day,venue,race,rows,source_url,collected_at):
    day=dt.date.fromisoformat(day).isoformat()
    if type(venue) is not int or venue not in VENUE_METRICS:
        raise ValueError('Venue measurement specification not registered')
    if type(race) is not int or not 1<=race<=12:
        raise ValueError('Invalid race')
    from urllib.parse import urlsplit
    u=urlsplit(source_url)
    if u.scheme!='https' or not u.hostname or u.username or u.password:
        raise ValueError('Invalid source URL')
    stamp=dt.datetime.fromisoformat(collected_at)
    if stamp.utcoffset() is None:
        raise ValueError('Timestamp requires offset')
    metrics=VENUE_METRICS[venue]
    seen=set();out=[]
    for row in rows:
        boat=row.get('boat')
        if type(boat) is not int or not 1<=boat<=6 or boat in seen:
            raise ValueError('Invalid or duplicate boat')
        seen.add(boat)
        normalized={'boat':boat}
        for metric in metrics:
            value=row.get(metric)
            if value is not None and (type(value) not in (int,float) or not math.isfinite(value) or value<=0):
                raise ValueError('Invalid measurement')
            normalized[metric]=value
        out.append(normalized)
    out.sort(key=lambda r:r['boat'])
    return dict(schema_version=1,date=day,venue=venue,race=race,metrics=list(metrics),
        source_url=source_url,collected_at=collected_at,reviewed=False,
        status='complete' if len(out)==6 and all(r[m] is not None for r in out for m in metrics) else 'partial',
        rows=out)


def measurement_ratings(snapshot):
    """Relative exhibition measurements, not isolated motor power or predictive ratings."""
    rows=snapshot.get("rows",[])
    if len(rows)!=6 or {r.get("boat") for r in rows}!=set(range(1,7)):
        return {}
    out={r["boat"]:{} for r in rows}
    for metric in ("straight_time","lap_time","turn_time"):
        vals=[r.get(metric) for r in rows]
        if not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in vals):
            continue
        for r,v in zip(rows,vals):
            rank=1+sum(x<v for x in vals)+(vals.count(v)-1)/2
            score=100*(6-rank)/5
            out[r["boat"]][metric]={"rank":rank,"score_100":round(score,2),"rating":5 if score>=80 else 4 if score>=65 else 3 if score>=45 else 2 if score>=25 else 1}
    return out
