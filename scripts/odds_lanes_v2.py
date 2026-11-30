"""Pure scheduling and supplemental merge contracts; no network or shared writes."""
import datetime as dt
from copy import deepcopy
from official_zero_odds_v2 import build_supplement

def lane(now, deadline):
    remaining=(deadline-now).total_seconds()
    if remaining<=0: return 'closed'
    return 'priority' if remaining<=300 else 'background'

def partition(now, targets):
    result={'priority':[], 'background':[], 'closed':[]}
    for target in sorted(targets):
        result[lane(now,target[0])].append(target)
    return result

def merge_observation(current, original, evidence):
    """Return a new snapshot only when the primary generation still matches.
    The caller must serialize publication with primary writers.
    """
    identity=('schema_version','date','venue','race','checked_at','is_fixed')
    if any(current.get(k)!=original.get(k) for k in identity):
        return None
    if current.get('is_fixed') is not False or current.get('odds')!=original.get('odds'):
        return None
    stamp=dt.datetime.fromisoformat(current['checked_at'])
    if stamp.utcoffset() is None: raise ValueError('Naive primary timestamp')
    from validate_odds_v2 import classify
    missing=classify(current)['missing']
    accepted=build_supplement(missing,evidence)
    out=deepcopy(current)
    merged={}
    for kind,keys in missing.items():
        for key in keys:
            candidates=[current.get('official_supplement',{}).get(kind,{}).get(key),accepted.get(kind,{}).get(key)]
            valid=[]
            for e in candidates:
                if not e: continue
                try:
                    seen=dt.datetime.fromisoformat(e['observed_at'])
                    if seen.utcoffset() is not None and seen>=stamp: valid.append((seen,e))
                except (ValueError,TypeError,KeyError): continue
            if valid: merged.setdefault(kind,{})[key]=max(valid,key=lambda v:v[0])[1]
    out['official_supplement']=merged
    return out
