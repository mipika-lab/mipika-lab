"""Strict candidate parser for official beforeinfo HTML. Audit before publication."""
import re
from probe_official_exhibition_v2 import Tables

def parse_rows(events):
    rows=[]; row=None; cell=None
    for e in events:
        if e[0]=='start' and e[1]=='tr': row=[]
        elif e[0]=='start' and e[1] in ('td','th') and row is not None: cell=[]
        elif e[0]=='text' and cell is not None: cell.append(e[1])
        elif e[0]=='end' and e[1] in ('td','th') and cell is not None:
            row.append(' '.join(cell));cell=None
        elif e[0]=='end' and e[1]=='tr' and row is not None:
            rows.append(row);row=None
    return rows

def parse(html):
    p=Tables();p.feed(html)
    timings=[]; starts=[]
    for table in p.tables:
        rows=parse_rows(table['events'])
        header=' '.join(' '.join(r) for r in rows[:2])
        if all(k in header for k in ('枠','展示','タイム','チルト')):
            values={}
            for row in rows:
                if len(row)<6 or not re.fullmatch('[1-6]',row[0]): continue
                boat=int(row[0])
                if not re.fullmatch(r'\d+\.\d{2}',row[4]) or not re.fullmatch(r'[+-]?\d+\.\d',row[5]): continue
                if boat in values: raise ValueError('Duplicate timing boat')
                values[boat]=(float(row[4]),float(row[5]))
            if len(values)==6: timings.append(values)
        if all(k in header for k in ('コース','並び','ST')):
            values={}
            for row in rows:
                if len(row)==1:
                    match=re.fullmatch(r'([1-6])\s+(F?\.?\d{2})',row[0].strip())
                    if not match: continue
                    boat_text,st=match.groups()
                elif len(row)>=3:
                    boat_text=row[0].strip(); st=row[-1].strip()
                    if not re.fullmatch('[1-6]',boat_text) or not re.fullmatch(r'F?\.?\d{2}',st): continue
                else: continue
                boat=int(boat_text)
                if boat in values: raise ValueError('Duplicate start boat')
                values[boat]=(len(values)+1,st)
            if len(values)==6: starts.append(values)
    if len(timings)!=1 or len(starts)!=1:
        raise ValueError('Official table layout or data incomplete')
    # Start table first-column semantics must be independently verified
    # against actual non-frame-order exhibitions before publishing.
    return [{'boat':b,'exhibition_time':timings[0][b][0],'tilt':timings[0][b][1],
             'candidate_course':starts[0][b][0],'candidate_st':starts[0][b][1]}
            for b in range(1,7)]

if __name__=='__main__':
    from probe_official_exhibition_v2 import URL
    from urllib.request import Request,urlopen
    import json
    from pathlib import Path
    with urlopen(Request(URL,headers={'User-Agent':'MipikaLabExhibitionAudit/1.0'}),timeout=30) as res:
        result=parse(res.read().decode('utf-8'))
    Path('official-exhibition-candidates.json').write_text(json.dumps({'source_url':URL,'reviewed':False,'rows':result},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Candidate rows:',len(result))
