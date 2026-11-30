"""Read F-holding count from a dated official race card, never infer current count."""
import re,unicodedata
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup
from urllib.parse import urlsplit,parse_qs
from audit_result_weather_official_v2 import RaceIdentity

class CardIdentity(RaceIdentity):
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            a=dict(attrs)
            u=urlsplit(a.get('href',''))
            if self.th and self.active and u.path=='/owpc/pc/race/racelist':
                self.selected.append(parse_qs(u.query))
        else:super().handle_starttag(tag,attrs)

def parse(html,day,venue,race):
    identity=CardIdentity();identity.feed(html)
    if identity.selected!=[dict(rno=[str(race)],jcd=[f'{venue:02d}'],hd=[day.replace('-','')])]:raise ValueError('Race identity mismatch')
    soup=BeautifulSoup(html,'html.parser')
    norm=lambda x:unicodedata.normalize('NFKC',x)
    hits=[]
    for tbody in soup.find_all('tbody'):
        cells=tbody.find_all('td',recursive=False)
        for tr in tbody.find_all('tr'):
            cells=tr.find_all('td',recursive=False)
            if not any(re.search(r'(?<!\d)5264\s*/\s*[AB][12](?!\d)',norm(c.get_text(' ',strip=True))) for c in cells):continue
            candidates=[]
            for c in cells:
                text=norm(c.get_text(' ',strip=True))
                if re.fullmatch(r'F\s*\d+\s*L\s*\d+\s*(?:0?\.\d+|[-ー])',text):
                    candidates.append(int(re.search(r'F\s*(\d+)',text)[1]))
            if len(candidates)!=1:raise ValueError('F field ambiguous')
            hits.extend(candidates)
    if len(hits)!=1:raise ValueError('Target racer not unique')
    return dict(observed_date=day,venue=venue,race=race,f_hold=hits[0],current_verified=False,source_url=f'https://www.boatrace.jp/owpc/pc/race/racelist?hd={day.replace("-","")}&jcd={venue:02d}&rno={race}')

def fetch(day,venue,race):
    url=f'https://www.boatrace.jp/owpc/pc/race/racelist?hd={day.replace("-","")}&jcd={venue:02d}&rno={race}'
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistory/1.0'}),timeout=25) as r:
        if r.geturl()!=url:raise ValueError('Race card redirect')
        return parse(r.read().decode('utf-8'),day,venue,race)
