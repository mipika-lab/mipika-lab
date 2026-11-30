import json
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import urlopen, Request
from scripts.collect_deadlines import Rows, parse
from scripts.official_zero_odds_v2 import parse_zero
from pathlib import Path
day=datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y%m%d')
base='https://www.boatrace.jp/owpc/pc/race/'
def get(page,venue):
    with urlopen(Request(f'{base}{page}?rno=1&jcd={venue:02d}&hd={day}',headers={'User-Agent':'MipikaLabSchedule/1.0'}),timeout=20) as r:
        return r.read().decode('utf-8')
for venue in [13,12,14,15,16,17,18,19,20,21,22,23,24,1,2,3,4,5,6,7,8,9,10,11]:
    try:
        html=get('racelist',venue)
        deadline=parse(html)
        if deadline.get('1'): break
    except Exception as e:
        print('Venue unavailable',venue,type(e).__name__)
else:
    raise RuntimeError('No scheduled venue found')
fixtures=[]
for page in ['racelist','oddstf','odds2tf','oddsk','odds3f','odds3t']:
    html=get(page,venue) if page!='racelist' else html
    p=Rows();p.feed(html)
    observed={}
    if page!='racelist': parse_zero(html,page,observed)
    fixtures.append({'page':page,'rows':p.rows,'observed':observed,'deadline':deadline.get('1')})
Path('/tmp/official-odds-fixtures.json').write_text(json.dumps(fixtures,ensure_ascii=False))
print('Official source fixture',day,venue, 'race 1')
