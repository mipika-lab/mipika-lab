"""Collect official assignment section evidence with explicit empty/unknown distinction."""
import datetime as dt,json,re
from pathlib import Path
from urllib.request import urlopen
from bs4 import BeautifulSoup
from build_live_schedule_v2 import JST
URL='https://www.boatrace.jp/owpc/pc/data/racersearch/profile?toban=5264'
def parse(html, registration='5264', name=None):
    soup=BeautifulSoup(html,'html.parser')
    headings=[h for h in soup.find_all(['h1','h2','h3','h4','h5']) if re.sub(r'\s+','',h.get_text()) in ('本日出走予定','出場予定')]
    if len(headings)!=2:raise ValueError('Assignment section identity missing')
    title=re.sub(r'\s+','',soup.get_text())
    if not re.search(r'(?<!\d)'+re.escape(str(registration))+r'(?!\d)', soup.get_text(' ',strip=True)) or (name and re.sub(r'\s+','',name) not in title):raise ValueError('Racer identity missing')
    sections={}
    for h in headings:
        label=re.sub(r'\s+','',h.get_text())
        # Walk document order until the next heading; retain raw evidence.
        pieces=[]
        tables=[]
        for el in h.next_elements:
            if el is h:continue
            if getattr(el,'name',None) in ('h1','h2','h3','h4','h5'):break
            if getattr(el,'name',None)=='table':
                tables.append([[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)] for tr in el.find_all('tr')])
            if isinstance(el,str) and el.strip():pieces.append(el.strip())
        raw=' '.join(pieces)
        compact=re.sub(r'\s+','',raw)
        empty='出走の予定はありません' in compact if label=='本日出走予定' else 'データがありません' in compact
        sections[label]=dict(status='explicit_empty' if empty and not tables else 'review_required',tables=tables,text=raw)
    if set(sections) != {'本日出走予定','出場予定'}:
        raise ValueError('Missing or duplicate assignment sections')
    return sections
def main():
    with urlopen(URL,timeout=30) as res:
        if res.geturl()!=URL:raise ValueError('Unexpected redirect')
        html=res.read().decode('utf-8')
    out=dict(schema_version=1,racer_id=5264,source_url=URL,collected_at=dt.datetime.now(JST).isoformat(),sections=parse(html),reviewed=False)
    out['verified_empty'] = {k: v['status']=='explicit_empty' for k,v in out['sections'].items()}
    out['publication_status'] = 'verified_empty' if all(out['verified_empty'].values()) else 'review_required'
    Path('assignment-preview.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:v['status'] for k,v in out['sections'].items()})
if __name__=='__main__':main()
