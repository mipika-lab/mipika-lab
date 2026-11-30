"""Aggregate verified winner courses, not inferred direct attacks."""
import json
from pathlib import Path
from collections import Counter

def aggregate(document):
    if document.get('unresolved_targets'):
        raise ValueError('Unresolved race identifiers')
    groups={c:dict(starts=0,wins=0,losses=0,special=0,winner_courses=Counter(),methods=Counter()) for c in range(1,7)}
    seen=set()
    for row in document['races']:
        key=(row['date'],row['venue'],row['race'])
        if key in seen: raise ValueError('Duplicate race')
        seen.add(key)
        c=row['course']
        if type(c) is not int or c not in groups: raise ValueError('Invalid course')
        g=groups[c]
        g['starts']+=1
        if row['status']=='matched_special':
            if row['finish'] not in ('F','落水','転覆'): raise ValueError('Unknown special finish')
            g['special']+=1
            continue
        if row['status']!='matched': raise ValueError('Unverified race')
        finish=str(row['finish'])
        winner=row['winner_course']
        method=row['winning_method_code']
        if finish not in ('1','2','3','4','5','6') or type(winner) is not int or winner not in groups or type(method) is not int:
            raise ValueError('Invalid matched record')
        if (finish=='1') != (winner==c): raise ValueError('Winner course contradicts finish')
        if finish=='1':
            g['wins']+=1
        else:
            g['losses']+=1
            g['winner_courses'][winner]+=1
            g['methods'][method]+=1
    result=[]
    for c,g in groups.items():
        losses=g['losses']
        result.append(dict(course=c,starts=g['starts'],wins=g['wins'],losses=losses,special=g['special'],
            winner_courses=[dict(course=w,count=g['winner_courses'][w],share_of_losses=g['winner_courses'][w]/losses if losses else None) for w in range(1,7)],
            winning_method_codes=dict(sorted(g['methods'].items()))))
    return dict(schema_version=1,definition='Winner actual course among verified normal losses; not direct attack attribution',total=len(seen),courses=result)

if __name__=='__main__':
    document=json.loads(Path('analysis-enrichment-review.json').read_text(encoding='utf-8'))
    output=aggregate(document)
    Path('course-loss-analysis-review.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
