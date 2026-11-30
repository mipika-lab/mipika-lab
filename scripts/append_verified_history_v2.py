"""Prepare a history update in memory; never publish or modify input files."""
from datetime import date
from html import escape
import re
from extract_analysis_targets_v2 import extract,VENUES
from merge_reviewed_races_v2 import key

def append_verified(html,rows):
    before=extract(html)
    if before['unresolved']:raise ValueError('Unresolved history')
    existing={key(r):r for r in before['races']}
    known=set(existing); added=[]; seen=set()
    for r in sorted(rows,key=key,reverse=True):
        k=key(r); day,v,n=k
        if k in seen:raise ValueError('Duplicate input')
        seen.add(k)
        expected=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
        if r.get('official_verified') is not True or r.get('source_racer')!=5264 or r.get('official_url')!=expected:raise ValueError('Official verification required')
        c,boat,finish,st=r['course'],r['boat'],str(r['finish']),r['st']
        order=r.get('official_course_order',[])
        if type(c) is not int or not 1<=c<=6 or type(boat) is not int or not 1<=boat<=6 or len(set(order))!=len(order) or len(order)<c or order[c-1]!=boat:raise ValueError('Invalid course evidence')
        if finish not in ('1','2','3','4','5','6','F','L','落水','転覆','失格','不完走') or not re.fullmatch(r'(?:F|L)?\.\d{2}',st):raise ValueError('Invalid result')
        if k in known:
            if existing[k]['course']!=c or existing[k]['finish']!=finish:raise ValueError('Existing race conflict')
            continue
        method=r.get('method') if finish=='1' else '—（1着以外）'
        if finish=='1' and method not in ('逃げ','差し','まくり','まくり差し','抜き','恵まれ'):raise ValueError('Invalid winning method')
        place=VENUES[v-1]; title=f'{day}　{place} {n}R'; detail=f'{c}コース ／ ST {st} ／ 決まり手 {method}'
        label=finish+'着' if finish.isdigit() else finish
        article=f'<article class="entry" data-3kado="unknown" data-course="{c}" data-finish="{escape(finish)}" data-frame="{boat}" data-place="{place}" data-search="{escape(title+" "+detail+" "+label)}"><div><strong>{title}</strong><div class="muted">{escape(detail)}</div></div><b class="finish">{escape(label)}</b></article>'
        group=f'{day[:7]} {place}'
        pattern=re.compile(r'(<details class="race-group" data-group="'+re.escape(group)+r'"><summary>)(.*?)(</summary><div class="group-items">)(.*?)(</div></details>)',re.S)
        match=pattern.search(html)
        if match:
            items=re.findall(r'<article class="entry".*?</article>',match[4],re.S)
            if ''.join(items)!=match[4]:raise ValueError('Unexpected group markup')
            items.append(article)
            def order_key(a):
                m=re.search(r'data-search="(\d{4}-\d{2}-\d{2})[^"]*?(\d{1,2})R',a)
                return m[1],int(m[2])
            items.sort(key=order_key,reverse=True)
            heading=f'{day[:4]}年{day[5:7]}月｜{place}　{len(items)}走'
            html=html[:match.start()]+match[1]+heading+match[3]+''.join(items)+match[5]+html[match.end():]
        else:
            marker='<div class="race-groups">'
            if html.count(marker)!=1:raise ValueError('Missing unique group container')
            # Keep late-arriving records in month order, not always at the top.
            pos=html.index(marker)+len(marker)
            for m in re.finditer(r'<details class="race-group" data-group="(\d{4}-\d{2}) [^"]+">',html[pos:]):
                if m[1]<=day[:7]:
                    pos+=m.start();break
            else:
                raise ValueError('Unsupported historical insertion')
            block=f'<details class="race-group" data-group="{group}"><summary>{day[:4]}年{day[5:7]}月｜{place}　1走</summary><div class="group-items">{article}</div></details>'
            html=html[:pos]+block+html[pos:]
        known.add(k);added.append(k)
    after=extract(html)
    if after['unresolved'] or {key(r) for r in after['races']}!=known or any(next(x for x in after['races'] if key(x)==k)!=v for k,v in existing.items()):raise ValueError('History integrity failure')
    return html,added
