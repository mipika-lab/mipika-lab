"""Plan incident/assignment review from saved race cards; never infer rest from gaps."""
import argparse
import json
from pathlib import Path
from datetime import date

def plan(root, target):
    date.fromisoformat(target)
    day = target.replace('-', '')
    current = {}
    previous = set()
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not folder.name.isdigit() or folder.name > day:
            continue
        for path in sorted(folder.glob('??-??.json')):
            doc = json.loads(path.read_text(encoding='utf-8'))
            if doc.get('date','').replace('-','') != folder.name:
                raise ValueError(f'Date mismatch: {path}')
            for reg, counts in doc['entries'].items():
                if folder.name == day:
                    row = current.setdefault(reg, {'F':0,'L':0,'races':[]})
                    row['races'].append(path.stem)
                    for kind in ('F','L'):
                        row[kind] = max(row[kind], counts[kind]['current'])
                elif any(counts[k]['current'] or counts[k].get('pending') for k in ('F','L')):
                    previous.add(reg)
    if not current:
        raise ValueError('No current race cards')
    rows = []
    for reg, row in sorted(current.items()):
        reason = 'current_FL' if row['F'] or row['L'] else 'historical_FL' if reg in previous else 'carryover_unknown'
        rows.append(dict(registration=reg, **row, priority=reason,
                         assignment_url='https://www.boatrace.jp/owpc/pc/data/racersearch/profile?toban='+reg,
                         pending_verified=False))
    rows.sort(key=lambda r: (['current_FL','historical_FL','carryover_unknown'].index(r['priority']),r['registration']))
    return {'date':target,'entries':rows,'historical_coverage_complete':False}

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('date')
    p.add_argument('--root',type=Path,default=Path('data/start-penalties'))
    p.add_argument('--output',type=Path,default=Path('.local/fl-review.json'))
    a=p.parse_args()
    result=plan(a.root,a.date)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for reason in ('current_FL','historical_FL','carryover_unknown'):
        print(reason,sum(r['priority']==reason for r in result['entries']))
