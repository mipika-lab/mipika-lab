"""Collect official result table evidence for missing race candidates; no automatic approval."""
import json,time,re
from pathlib import Path
from urllib.request import urlopen
from bs4 import BeautifulSoup
from audit_result_weather_official_v2 import RaceIdentity
def audit(t):
    day,v,n=t['date'],t['venue'],t['race']
    hd=day.replace('-','')
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={hd}&jcd={v:02d}&rno={n}'
    with urlopen(url,timeout=25) as res:
        if res.geturl()!=url:raise ValueError('Redirect')
        html=res.read().decode('utf-8')
    p=RaceIdentity();p.feed(html)
    if p.selected!=[dict(rno=[str(n)],jcd=[f'{v:02d}'],hd=[hd])]:raise ValueError('Race identity mismatch')
    soup=BeautifulSoup(html,'html.parser')
    candidates=[]
    for table in soup.find_all('table'):
        rows=[]
        for tr in table.find_all('tr'):
            if tr.find_parent('table') is not table:continue
            cells=tr.find_all(['td','th'],recursive=False)
            if cells:rows.append([c.get_text(' ',strip=True) for c in cells])
        if any(re.search(r'(?<!\d)5264(?!\d)',c) for row in rows for c in row):
            candidates.append(rows)
    if not candidates:raise ValueError('Target registration number not found in official table')
    return dict(date=day,venue=v,race=n,source_url=url,archive_finish=t.get('finish'),archive_course=t.get('course'),candidate_tables=candidates,reviewed=False)
def main():
    data=json.loads(Path('missing-races-preview.json').read_text(encoding='utf-8'))
    rows=[]
    for t in data['races']:
        try:r=audit(t)
        except Exception as e:r=dict(date=t['date'],venue=t['venue'],race=t['race'],error=str(e),reviewed=False)
        rows.append(r);print(json.dumps(r,ensure_ascii=False),flush=True);time.sleep(1)
    Path('missing-official-result-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert rows and all('error' not in r for r in rows),'Official evidence incomplete'
if __name__=='__main__':main()
