"""Inventory official venue links and tide evidence; no automatic approval."""
import json,re,time
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urljoin,urlparse
from bs4 import BeautifulSoup
def main():
    rows=[]
    for v in range(1,25):
        url=f'https://www.boatrace.jp/owpc/pc/data/stadium?jcd={v:02d}'
        row=dict(venue=v,source_url=url,reviewed=False)
        try:
            with urlopen(url,timeout=20) as res:
                if res.geturl()!=url:raise ValueError('Redirect')
                s=BeautifulSoup(res.read(),'html.parser')
            row['tidal_labels']=[x.get_text(' ',strip=True) for x in s.find_all(['tr','dl']) if '干満差' in x.get_text()]
            row['links']=[dict(label=a.get_text(' ',strip=True),url=urljoin(url,a['href'])) for a in s.select('a[href]') if re.search('公式|ホームページ|オリジナル展示|展示タイム|水面',a.get_text(' ',strip=True)) and urlparse(urljoin(url,a['href'])).scheme in ('https','http')]
        except Exception as e:row['error']=str(e)
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True);time.sleep(1)
    Path('venue-source-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert len(rows)==24 and all('error' not in r for r in rows)
if __name__=='__main__':main()
