from urllib.request import Request,urlopen
from datetime import date
try:
    from .collect_deadlines import Rows
except ImportError:
    from collect_deadlines import Rows

def parse_zero(html,page):
    p=Rows()
    p.feed(html)
    rows=p.rows
    result={}
    if page=="oddstf":
        for kind,label,zero in [('win','単勝オッズ','0.0'),('place','複勝オッズ','0.0-0.0')]:
            indices=[i for i,r in enumerate(rows) if len(r)==3 and r[2]==label]
            if len(indices)!=1:
                raise ValueError('Unexpected official table')
            body=rows[indices[0]+1:indices[0]+7]
            if len(body)!=6 or any(len(r)!=3 for r in body) or {r[0] for r in body}!=set('123456'):
                raise ValueError('Incomplete official table')
            result[kind]=[r[0] for r in body if r[2]==zero]
    elif page=="odds2tf":
        headers=[i for i,r in enumerate(rows) if len(r)==12 and r[::2]==list('123456')]
        if len(headers)!=2:
            raise ValueError('Unexpected quinella table')
        body=rows[headers[1]+1:headers[1]+6]
        if len(body)!=5 or any(len(r)!=12 for r in body):
            raise ValueError('Incomplete quinella table')
        result['quinella']=[]
        for n,row in enumerate(body,2):
            for i in range(6):
                b,v=row[2*i:2*i+2]
                if i+1<n:
                    if b!=str(n):
                        raise ValueError('Unexpected quinella key')
                    if v=='0.0':
                        result['quinella'].append(f'{i+1}-{b}')
    else:
        raise ValueError('Unsupported page')
    return result

def fetch_zero(day,venue,race,kinds):
    day=date.fromisoformat(day)
    result={}
    sources={}
    for page,types in [('oddstf',{'win','place'}),('odds2tf',{'quinella'})]:
        if not types.intersection(kinds):
            continue
        url=f'https://www.boatrace.jp/owpc/pc/race/{page}?rno={race}&jcd={venue:02d}&hd={day:%Y%m%d}'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabSchedule/1.0'}),timeout=20) as response:
            result.update(parse_zero(response.read().decode('utf-8'),page))
        sources[page]=url
    return {'zero_odds':result,'sources':sources}
