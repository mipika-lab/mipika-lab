"""Prepare a complete history/analysis bundle; do not change the working source."""
import argparse,json,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from merge_incremental_analytics_v2 import prepare
from build_official_weather_preview_v2 import collect
from merge_reviewed_races_v2 import key

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--preview',type=Path,default=Path('incremental-preview'))
    parser.add_argument('--output',type=Path,default=Path('incremental-bundle'))
    args=parser.parse_args()
    if args.output.exists():raise ValueError('Output must not exist')
    report=json.loads((args.preview/'report.json').read_text())
    if report['status']!='preview' or report['errors']:raise ValueError('Blocked history')
    added={tuple(k) for k in report['added']}
    if len(added)!=len(report['added']):raise ValueError('Duplicate added identity')
    verified=[r for r in report['verified'] if key(r) in added]
    if len(verified)!=len(added):raise ValueError('Missing verified records')
    sources=['index.html','data/field-analysis-v2.json','data/winner-course-analysis-v2.json','data/weather-condition-analysis-v2.json']
    original={p:Path(p).read_bytes() for p in sources}
    before=original['index.html'].decode('utf-8')
    after=(args.preview/'index.html').read_text(encoding='utf-8')
    field=json.loads(original[sources[1]])
    weather=json.loads(original[sources[3]])
    if json.loads(original[sources[2]])!=field['all']:raise ValueError('Existing winner analysis mismatch')
    registry=json.loads(Path('racer-registry-v2.json').read_text()) if added else {'5264':'female'}
    normal=[r for r in verified if str(r['finish']) in ('1','2','3','4','5','6')]
    with ThreadPoolExecutor(max_workers=2) as pool:observations=list(pool.map(collect,normal))
    outputs=prepare(before,after,verified,registry,field,weather,observations)
    args.output.mkdir()
    payload={'index.html':after.encode('utf-8')}
    for name,data in outputs.items():
        p='data/'+name
        payload[p]=json.dumps(data,ensure_ascii=False,indent=2).encode('utf-8') if added else original[p]
    for p,blob in payload.items():
        dest=args.output/p
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(blob)
    manifest=dict(status='validated',added=sorted(added),baseline={p:digest(v) for p,v in original.items()},output={p:digest(v) for p,v in payload.items()},pending=report['pending'])
    (args.output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    (args.output/'evidence.json').write_text(json.dumps(dict(verified=verified,weather=observations),ensure_ascii=False,indent=2))
    print('Validated bundle:',len(added),'additions,',len(payload),'files')
if __name__=='__main__':main()
