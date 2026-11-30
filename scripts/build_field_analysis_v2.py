"""Partition verified race history by verified field composition."""
import json
from pathlib import Path
from classify_race_field_v2 import classify_field
from build_winner_course_analysis_v2 import aggregate

def build(doc,registry):
    overall=aggregate(doc)
    if registry.get('5264')!='female':
        raise ValueError('Target registration not verified')
    buckets={k:[] for k in ('women','mixed','unknown')}
    for row in doc['races']:
        ids=row.get('field_racer_ids')
        racers=[{'number':i} for i in ids] if isinstance(ids,list) else []
        category=classify_field(racers,registry)
        buckets[category].append(row)
    groups={k:aggregate({'races':rows}) for k,rows in buckets.items()}
    assert sum(g['total'] for g in groups.values())==overall['total']
    for c in range(1,7):
        for key in ('starts','normal_starts','wins','losses','special'):
            assert sum(g['courses'][c][key] for g in groups.values())==overall['courses'][c][key]
    by_race={}
    for category,rows in buckets.items():
        for row in rows:
            key=f"{row['date']}:{row['venue']}:{row['race']}"
            if key in by_race:
                raise ValueError('Duplicate classification identity')
            by_race[key]=category if row.get('status') in ('matched','matched_special') else 'unknown'
    return {'race_fields':by_race,'schema_version':1,'classification':'race field composition, not meeting classification','all':overall,**groups}

if __name__=='__main__':
    doc=json.loads(Path('analysis-enrichment-review.json').read_text(encoding='utf-8'))
    registry=json.loads(Path('racer-registry-v2.json').read_text(encoding='utf-8'))
    result=build(doc,registry)
    Path('field-analysis-v2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for k in ('all','women','mixed','unknown'):
        print(k,result[k]['total'])
