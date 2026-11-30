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
    rows=[]
    for day,n in [('20261126',1),('20261128',1),('20261124',6)]:
        url=f'https://www.boatrace-tokuyama.jp/tenji-keisoku/m/?day={day}&race={n}'
        s=get(url);t=s.get_text(' ',strip=True)
        date=f'{day[:4]}年{int(day[4:6])}月{int(day[6:])}日'
        assert date in re.sub(r'\s+','',t) and '徳山独自計測値' in re.sub(r'\s+','',t)
        # Preserve DOM evidence including image attributes for boat identification.
        candidates=[str(e) for e in s.find_all(['tr','div','li']) if 'まわり足' in e.get_text() and '一周' in e.get_text() and len(e.get_text())<450]
        assert candidates,'No measurement blocks'
        rows.append(dict(date=day,race=n,url=url,blocks=candidates,verified=False))
        Path(f'tokuyama-{day}-{n}.html').write_text(str(s),encoding='utf-8')
    Path('tokuyama-original-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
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
