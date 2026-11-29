"""Compare official candidate extraction to archived exhibition API, without publishing."""
import json
import time
import os
from pathlib import Path
from urllib.request import Request,urlopen
from extract_analysis_targets_v2 import extract
from extract_exhibition_v2 import extract_exhibition
from extract_official_exhibition_v2 import parse

def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabExhibitionAudit/1.0'}),timeout=30) as r:
        return r.read().decode('utf-8')

def main():
    rows=extract(Path('index.html').read_text(encoding='utf-8'))['races']
    targets=[r for r in rows if str(r['finish']) in ('1','2','3','4','5','6')]
    docs={}; selected={}; report=[]
    for t in reversed(targets):
        if len(selected)==3: break
        day=t['date']; venue=t['venue']; race=t['race']
        try:
            if day not in docs:
                compact=day.replace('-','')
                docs[day]=json.loads(fetch(f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{compact}.json'))
                time.sleep(1)
            d=extract_exhibition(docs[day],day,venue,race)
            if not d or d['status']!='complete': continue
            nonframe=any(r['boat']!=r['course'] for r in d['rows'])
            key='nonframe' if nonframe else 'amagasaki' if venue==13 else 'other'
            if key not in selected: selected[key]=(t,d)
        except Exception as e:
            print('Archive lookup:',day,type(e).__name__)
        if len(docs)>=25: break
    for category,(t,d) in selected.items():
        day=t['date']; venue=t['venue']; race=t['race']
        url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day.replace("-","")}&jcd={venue:02d}&rno={race}'
        item=dict(category=category,date=day,venue=venue,race=race,url=url,reference=d['rows'],differences=[])
        try:
            html=fetch(url)
            Path(f'official-beforeinfo-{venue:02d}-{race}-{day}.html').write_text(html,encoding='utf-8')
            from probe_official_exhibition_v2 import Tables
            from extract_official_exhibition_v2 import parse_rows
            p=Tables();p.feed(html)
            item['table_rows']=[parse_rows(t['events'])[:12] for t in p.tables]
            actual=parse(html)
            item['candidates']=actual
            for r in actual:
                expected=d['rows'][r['boat']-1]
                st=r['candidate_st']
                numeric=(-1 if st.startswith('F') else 1)*int(st.replace('F','').replace('.',''))/100
                for field,value in [('exhibition_time',r['exhibition_time']),('tilt',r['tilt']),('course',r['candidate_course']),('start_timing',numeric)]:
                    if expected[field]!=value: item['differences'].append(dict(boat=r['boat'],field=field,official_candidate=value,archive=expected[field]))
            item['status']='match' if len(actual)==6 and not item['differences'] else 'mismatch'
        except Exception as e:
            item['status']='error';item['error']=f'{type(e).__name__}: {e}'
            print(category,item['error'],flush=True)
        report.append(item)
        time.sleep(1)
    Path('official-exhibition-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
        f.write('### Official exhibition comparison\n\n| Category | Date | Venue/Race | Status | Differences | Error |\n|---|---|---|---|---:|---|\n')
        for item in report:
            f.write(f'| {item["category"]} | {item["date"]} | {item["venue"]}/{item["race"]} | {item["status"]} | {len(item["differences"])} | {item.get("error","").replace(chr(124),"/")} |\n')
        for item in report:
            if item['status']=='error':
                f.write(f'\n### {item["category"]} diagnostic\n\n')
                f.write('```text\n'+json.dumps(item.get('table_rows',[]),ensure_ascii=False)[:18000]+'\n```\n')
    assert set(selected)=={'nonframe','amagasaki','other'},'Missing required sample categories'
    assert all(i['status']=='match' for i in report),'Official extraction needs review'

if __name__=='__main__': main()
