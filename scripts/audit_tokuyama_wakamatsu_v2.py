"""Inspect confirmed official sources without assigning unverified boat identities or tide datum."""
import json,re,sys
from pathlib import Path
from urllib.request import urlopen
from bs4 import BeautifulSoup
def get(url):
    with urlopen(url,timeout=25) as r:
        if r.geturl()!=url:raise ValueError('Unexpected redirect')
        return BeautifulSoup(r.read(),'html.parser')
def tokuyama():
    import traceback
    rows=[]
    for day,n in [('20261126',1),('20261128',1),('20261124',6)]:
        url=f'https://www.boatrace-tokuyama.jp/tenji-keisoku/m/?day={day}&race={n}'
        row=dict(date=day,race=n,url=url,verified=False)
        try:
            with urlopen(url,timeout=25) as response:
                raw=response.read()
                row['final_url']=response.geturl()
                row['http_status']=response.status
            Path(f'tokuyama-{day}-{n}.html').write_bytes(raw)
            s=BeautifulSoup(raw,'html.parser')
            t=s.get_text(' ',strip=True)
            row['text_excerpt']=t[:2500]
            date=f'{day[:4]}年{int(day[4:6])}月{int(day[6:])}日'
            compact=re.sub(r'\s+','',t)
            row['date_label_found']=date in compact
            row['measurement_label_found']='徳山独自計測値' in compact
            row['blocks']=[str(e) for e in s.find_all(['tr','div','li']) if 'まわり足' in e.get_text() and '一周' in e.get_text() and len(e.get_text())<450]
            # Known same-origin HTTPS-to-HTTP downgrade: evidence only.
            if row['final_url'] not in (url,url.replace('https://','http://',1)):
                raise ValueError('Unexpected redirect')
            row['transport_secure']=row['final_url'].startswith('https://')
            from extract_tokuyama_original_preview_v2 import extract
            row['measurements']=extract(raw,day,n)
            row['publication_allowed']=False
            if not row['date_label_found']:raise ValueError('Expected date label absent')
            if not row['measurement_label_found']:raise ValueError('Expected measurement label absent')
            if not row['blocks']:raise ValueError('No measurement blocks')
        except Exception as e:
            row['error']=f'{type(e).__name__}: {e}'
            traceback.print_exc()
        rows.append(row)
        print(json.dumps({k:v for k,v in row.items() if k!='blocks'},ensure_ascii=False),flush=True)
    Path('tokuyama-original-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert all('error' not in r for r in rows),'Inspect per-race diagnostic report'
def wakamatsu():
    url='https://www.wmb.jp/sp/index.php?page=datafile-tide_table'
    s=get(url);rows=[]
    for table in s.find_all('table'):
        t=table.get_text(' ',strip=True)
        if '干潮' in t and '満潮' in t:
            rows.append([[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)] for tr in table.find_all('tr')])
    assert rows,'Official tide table not found'
    Path('wakamatsu-tide-review.json').write_text(json.dumps(dict(source_url=url,tables=rows,datum_verified=False,reference_only=True),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    {'tokuyama':tokuyama,'wakamatsu':wakamatsu}[sys.argv[1]]()
