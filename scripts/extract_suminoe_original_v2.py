"""Suminoe independent exhibition parser with explicit date/race identity."""
import re
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from build_original_exhibition_v2 import build_original_exhibition

def extract(html,day,race,url,stamp):
    soup=BeautifulSoup(html,'html.parser')
    expected={'raceDate':[day.replace('-','')],'raceNumber':[str(race)],'raceType':['exhibition'],'stadium':['12suminoe']}
    links=[urlparse(e.get('src') or e.get('href') or '') for e in soup.select('iframe[src],a[href]')]
    if not any(u.scheme=='https' and u.hostname=='front.player.boatrace-cdn.jp' and u.path=='/player/vod' and all(parse_qs(u.query).get(k)==v for k,v in expected.items()) for u in links):
        raise ValueError('Date/race identity unavailable')
    candidates=[]
    for table in soup.find_all('table'):
        header=''.join(x.get_text('',strip=True) for x in table.find_all('th'))
        if not all(k in header for k in ('枠','一周','まわり足','展示')):continue
        rows=[]
        for tr in table.find_all('tr'):
            cells=tr.find_all('td',recursive=False)
            if len(cells)<7:continue
            b=cells[0].get_text(strip=True)
            if not re.fullmatch('[1-6]',b):continue
            regs=[parse_qs(urlparse(a['href']).query).get('toban',[''])[0] for a in cells[1].select('a[href]')]
            if not any(re.fullmatch(r'[0-9]{4}',x) for x in regs):raise ValueError('Racer identity unavailable')
            def value(cell):
                x=cell.get_text(strip=True)
                if x in ('','-','--','―','未計測'):return None
                if not re.fullmatch(r'[0-9]{1,2}\.[0-9]{2}',x):raise ValueError('Invalid measurement')
                return float(x)
            rows.append(dict(boat=int(b),lap_time=value(cells[-2]),turn_time=value(cells[-1])))
        if sorted(x['boat'] for x in rows)==list(range(1,7)):candidates.append(rows)
    if len(candidates)!=1:raise ValueError('Missing or ambiguous measurement table')
    return build_original_exhibition(day,12,race,candidates[0],url,stamp)
