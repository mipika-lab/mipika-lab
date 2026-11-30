"""Validate exact bundle contents against the current checkout before staging."""
import argparse,hashlib,json
from pathlib import Path
from extract_analysis_targets_v2 import extract
from merge_reviewed_races_v2 import key

FILES=('index.html','data/field-analysis-v2.json','data/winner-course-analysis-v2.json','data/weather-condition-analysis-v2.json')
def digest(blob):return hashlib.sha256(blob).hexdigest()
def validate(root,bundle):
    manifest=json.loads((bundle/'manifest.json').read_text())
    if manifest.get('status')!='validated' or set(manifest['baseline'])!=set(FILES) or set(manifest['output'])!=set(FILES):raise ValueError('Invalid manifest')
    before={p:(root/p).read_bytes() for p in FILES}
    after={p:(bundle/p).read_bytes() for p in FILES}
    for p in FILES:
        if digest(before[p])!=manifest['baseline'][p]:raise ValueError('Baseline changed: '+p)
        if digest(after[p])!=manifest['output'][p]:raise ValueError('Bundle damaged: '+p)
    old=extract(before['index.html'].decode('utf-8'))
    new=extract(after['index.html'].decode('utf-8'))
    if old['unresolved'] or new['unresolved']:raise ValueError('Unresolved race identity')
    a={key(r):r for r in old['races']};b={key(r):r for r in new['races']}
    added={tuple(k) for k in manifest['added']}
    if len(added)!=len(manifest['added']) or added!=set(b)-set(a) or any(b.get(k)!=v for k,v in a.items()):raise ValueError('History delta mismatch')
    field=json.loads(after[FILES[1]]);winner=json.loads(after[FILES[2]]);weather=json.loads(after[FILES[3]])
    if field['all']!=winner or field['all']['total']!=len(b) or set(field['race_fields'])!={f'{d}:{v}:{n}' for d,v,n in b}:raise ValueError('Field/winner mismatch')
    if sum(field[k]['total'] for k in ('women','mixed','unknown'))!=len(b):raise ValueError('Classification mismatch')
    for category in ('all','women','mixed','unknown'):
        if sum(g['starts'] for g in field[category]['courses'].values())!=field[category]['total']:raise ValueError('Course count mismatch')
    count=sum(str(r['finish']) in ('1','2','3','4','5','6') for r in b.values())
    if weather['normal_total']!=count or sum(g['starts'] for g in weather['groups'] if g['dimension']=='wind_speed')!=count:raise ValueError('Weather count mismatch')
    if not added and before!=after:raise ValueError('No-op changed source')
    return dict(added=len(added),history=len(b),normal=count)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--bundle',type=Path,default=Path('incremental-bundle'))
    args=p.parse_args()
    print(json.dumps(validate(args.root,args.bundle)))
