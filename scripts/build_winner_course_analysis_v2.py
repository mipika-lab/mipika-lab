"""Aggregate verified losing races by winner's actual course, not direct attack."""
import json
from pathlib import Path

def aggregate(doc):
    if doc.get('unresolved_targets'):
        raise ValueError('Unresolved targets')
    groups={c:dict(starts=0,wins=0,losses=0,special=0,winner_courses={str(i):0 for i in range(1,7)},methods={},win_methods={},loss_by_course_method={str(i):{} for i in range(1,7)}) for c in range(1,7)}
    seen=set()
    for row in doc['races']:
        key=tuple(row[k] for k in ('date','venue','race'))
        if key in seen: raise ValueError('Duplicate race')
        seen.add(key)
        c=row['course']
        if type(c) is not int or c not in groups: raise ValueError('Invalid course')
        g=groups[c]
        finish=str(row['finish'])
        g['starts']+=1
        if row['status']=='matched_special':
            if finish not in ('F','落水','転覆'): raise ValueError('Unknown special finish')
            g['special']+=1
            continue
        if row['status']!='matched' or finish not in ('1','2','3','4','5','6'):
            raise ValueError('Unverified result')
        winner=row['winner_course']
        method=row['winning_method_code']
        if type(winner) is not int or winner not in groups or type(method) is not int:
            raise ValueError('Invalid winner metadata')
        if (winner==c)!=(finish=='1'): raise ValueError('Winner/course conflict')
        m=str(method)
        if finish=='1':
            g['wins']+=1
            g['win_methods'][m]=g['win_methods'].get(m,0)+1
            continue
        g['losses']+=1
        g['winner_courses'][str(winner)]+=1
        cross=g['loss_by_course_method'][str(winner)]
        cross[m]=cross.get(m,0)+1
        g['methods'][m]=g['methods'].get(m,0)+1
    for g in groups.values():
        g['winner_share_pct']={k:round(100*v/g['losses'],2) if g['losses'] else None for k,v in g['winner_courses'].items()}
        normal=g['wins']+g['losses']
        g['normal_starts']=normal
        def pct(n):
            return round(100*n/normal,2) if normal else None
        g['win_method_pct']={k:pct(v) for k,v in g['win_methods'].items()}
        g['loss_method_pct']={k:pct(v) for k,v in g['methods'].items()}
        g['loss_by_course_method_pct']={c:{m:pct(n) for m,n in methods.items()} for c,methods in g['loss_by_course_method'].items()}
    return dict(schema_version=2,definition='Winner actual course among verified normal losses; not direct attack',total=len(seen),courses=groups)

if __name__=='__main__':
    doc=json.loads(Path('analysis-enrichment-review.json').read_text(encoding='utf-8'))
    result=aggregate(doc)
    Path('winner-course-analysis-v2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
