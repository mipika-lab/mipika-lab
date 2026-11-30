"""Cross-check completed archive candidates against official result and start tables."""
import re
import unicodedata
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup
from audit_result_weather_official_v2 import RaceIdentity

METHODS={1:'逃げ',2:'差し',3:'まくり',4:'まくり差し',5:'抜き',6:'恵まれ'}
FINISH={'落':'落水','転':'転覆','F':'F'}

def verify_html(candidate,html):
    day,v,n=candidate['date'],candidate['venue'],candidate['race']
    if candidate.get('source_racer')!=5264 or candidate.get('status') not in ('matched','matched_special'):
        raise ValueError('Unverified candidate')
    identity=RaceIdentity();identity.feed(html)
    if identity.selected!=[dict(rno=[str(n)],jcd=[f'{v:02d}'],hd=[day.replace('-','')])]:
        raise ValueError('Official identity mismatch')
    soup=BeautifulSoup(html,'html.parser')
    norm=lambda s:unicodedata.normalize('NFKC',s.strip())
    matches=[]; winner=[]
    for table in soup.find_all('table'):
        header=table.find('tr')
        if not header:continue
        headings=[c.get_text(strip=True) for c in header.find_all(['th','td'])]
        if headings[:3]!=['着','枠','ボートレーサー']:continue
        for tr in table.find_all('tr'):
            cells=[norm(c.get_text(' ',strip=True)) for c in tr.find_all('td',recursive=False)]
            if len(cells)<3:continue
            if re.search(r'(?<!\d)5264(?!\d)',cells[2]):matches.append(cells)
            if cells[0]=='1':winner.append(cells)
    if len(matches)!=1 or len(winner)!=1:raise ValueError('Missing unique result or winner')
    own=matches[0]; finish=FINISH.get(own[0],own[0])
    if finish!=str(candidate['finish']):raise ValueError('Finish mismatch')
    boat=int(own[1]); order=[]; timings={}; methods={}
    for node in soup.select('.table1_boatImage1'):
        number=node.select_one('.table1_boatImage1Number')
        timing=node.select_one('.table1_boatImage1TimeInner')
        if number is None or timing is None:raise ValueError('Incomplete start row')
        frame=int(norm(number.get_text(strip=True)))
        if frame not in range(1,7) or frame in timings:raise ValueError('Invalid start order')
        parts=norm(timing.get_text(' ',strip=True)).split()
        if not parts or not re.fullmatch(r'(?:F|L)?\.\d{2}',parts[0]):raise ValueError('Invalid ST')
        order.append(frame);timings[frame]=parts[0];methods[frame]=' '.join(parts[1:])
    if boat not in order or order.index(boat)+1!=candidate['course']:raise ValueError('Course mismatch')
    if not 2<=len(order)<=6:raise ValueError('Incomplete course order')
    winboat=int(winner[0][1]);method=methods.get(winboat)
    if not method or method not in METHODS.values():raise ValueError('Missing winning method')
    if candidate['status']=='matched':
        if winboat!=candidate['winner_entry'] or order.index(winboat)+1!=candidate['winner_course'] or method!=METHODS.get(candidate['winning_method_code']):
            raise ValueError('Winner metadata mismatch')
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    return dict(candidate,boat=boat,st=timings[boat],method=method,official_course_order=order,official_url=url,official_verified=True,accident_verified=False,rating_verified=False)

def fetch_verified(candidate):
    day,v,n=candidate['date'],candidate['venue'],candidate['race']
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistory/1.0'}),timeout=25) as response:
        if response.geturl()!=url:raise ValueError('Official result redirect')
        html=response.read().decode('utf-8')
    return verify_html(candidate,html)
