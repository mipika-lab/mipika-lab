"""Classify race composition using an explicitly verified racer registry.
Race composition is not necessarily the organizer's event classification.
"""
def classify_field(racers, registry):
    if not isinstance(racers,list) or len(racers)!=6:
        return 'unknown'
    ids=[r.get('number') for r in racers]
    if any(type(i) is not int or i<=0 for i in ids) or len(set(ids))!=6 or 5264 not in ids:
        return 'unknown'
    sexes=[registry.get(str(i)) for i in ids]
    if any(s not in ('female','male') for s in sexes):
        return 'unknown'
    if all(s=='female' for s in sexes):
        return 'women'
    if 'female' in sexes and 'male' in sexes:
        return 'mixed'
    return 'unknown'
