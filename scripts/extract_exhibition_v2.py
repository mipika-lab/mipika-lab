"""Normalize exhibition-only fields from the existing public program API."""
import math

def numeric(value, positive=False):
    if type(value) not in (int,float) or not math.isfinite(value) or (positive and value<=0):
        return None
    return value

def extract_exhibition(doc,day,venue,race):
    identity=(day,venue,race)
    program=doc['programs']['stadiums'][str(venue)]['races'][str(race)]
    if (program.get('date'),program.get('stadium_number'),program.get('race_number'))!=identity:
        raise ValueError('Program identity mismatch')
    preview=program.get('preview')
    if not preview: return None
    if (preview.get('date'),preview.get('stadium_number'),preview.get('race_number'))!=identity:
        raise ValueError('Preview identity mismatch')
    racers=preview.get('racers') or {}
    if not racers: return None
    rows=[]
    for key,r in racers.items():
        if key not in '123456' or len(key)!=1 or r.get('entry_number')!=int(key):
            raise ValueError('Invalid boat identity')
        course=r.get('course_number')
        rows.append(dict(boat=int(key),course=course if type(course) is int and 1<=course<=6 else None,
            exhibition_time=numeric(r.get('exhibition_time'),True),
            start_timing=numeric(r.get('start_timing')),
            start_timing_source=r.get('start_timing_source') if isinstance(r.get('start_timing_source'),str) else None,
            tilt=numeric(r.get('tilt_adjustment')),
            lap_time=None,straight_time=None))
    courses=[r['course'] for r in rows if r['course'] is not None]
    if len(courses)!=len(set(courses)): raise ValueError('Duplicate exhibition course')
    rows.sort(key=lambda r:r['boat'])
    return dict(date=day,venue=venue,race=race,source='BoatraceOpenAPI (unofficial)',status='complete' if len(rows)==6 and all(r['course'] is not None and r['exhibition_time'] is not None and r['start_timing'] is not None and r['tilt'] is not None for r in rows) else 'partial',rows=rows)
