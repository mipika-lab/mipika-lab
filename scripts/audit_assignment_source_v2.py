"""Inspect official racer assignment page; do not infer future meetings."""
import json
from pathlib import Path
from urllib.request import urlopen
from bs4 import BeautifulSoup
URL='https://www.boatrace.jp/owpc/pc/data/racersearch/season?toban=5264'
def main():
    with urlopen(URL,timeout=30) as res:
        final=res.geturl()
        html=res.read().decode('utf-8')
    soup=BeautifulSoup(html,'html.parser')
    text=soup.get_text(' ',strip=True)
    if '5264' not in text or '登' not in text or 'みひ果' not in text:
        raise ValueError('Racer identity not established')
    rows=[]
    for table in soup.find_all('table'):
        rows.append([[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)] for tr in table.find_all('tr')])
    links=[dict(label=a.get_text(' ',strip=True),href=a.get('href')) for a in soup.select('a[href]') if any(k in a.get_text(' ',strip=True) for k in ('あっせん','出場予定','出走予定'))]
    Path('assignment-source-review.json').write_text(json.dumps(dict(source_url=final,racer_id=5264,tables=rows,links=links,reviewed=False),ensure_ascii=False,indent=2),encoding='utf-8')
    Path('assignment-source.html').write_text(html,encoding='utf-8')
    print('Tables:',len(rows),'Assignment links:',links)
    assert rows or links,'No candidate source structure'
if __name__=='__main__':main()
