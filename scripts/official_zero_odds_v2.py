from urllib.request import Request,urlopen
from datetime import date, datetime, timezone
import re
try:
    from .collect_deadlines import Rows
except ImportError:
    from collect_deadlines import Rows

def parse_multi(rows,page,observed=None):
    from itertools import combinations, permutations
    boats=list('123456')
    headers=[i for i,r in enumerate(rows) if len(r)==12 and r[::2]==boats]
    expected_headers=2 if page=='odds2tf' else 1
    if len(headers)!=expected_headers:
        raise ValueError('Unexpected odds headers: '+page)
    start=headers[0]+1
    result={}
    def verify(kind,values,expected,zero):
        if len(values)!=len(expected) or set(values)!=set(expected):
            raise ValueError('Invalid key coverage: '+kind)
        if observed is not None: observed[kind]=dict(values)
        result[kind]=sorted(k for k,v in values.items() if v==zero)
    def put(values,key,value):
        if key in values: raise ValueError('Duplicate odds key '+key)
        values[key]=value
    if page in ('odds2tf','oddsk'):
        values={}
        body=rows[start:start+5]
        if len(body)!=5 or any(len(r)!=12 for r in body):
            raise ValueError('Invalid pair table')
        for j,row in enumerate(body):
            for i,a in enumerate(boats):
                b,v=row[2*i:2*i+2]
                if page=='oddsk':
                    if i>j:
                        if b or v: raise ValueError('Unexpected empty cell')
                        continue
                    expected=boats[j+1]
                else:
                    expected=[x for x in boats if x!=a][j]
                if b!=expected: raise ValueError('Invalid pair key')
                put(values,a+'-'+b,v)
        if page=='oddsk':
            verify('quinella_place',values,['-'.join(x) for x in combinations(boats,2)],'0.0-0.0')
        else:
            verify('exacta',values,['-'.join(x) for x in permutations(boats,2)],'0.0')
    elif page=='odds3f':
        values={}
        plan=[(b,c,j==0) for b in boats[1:-1] for j,c in enumerate(x for x in boats if x>b)]
        body=rows[start:start+len(plan)]
        if len(body)!=len(plan): raise ValueError('Incomplete trio table')
        for row,(b,c,first) in zip(body,plan):
            width=3 if first else 2
            if len(row)!=6*width: raise ValueError('Unexpected trio row width')
            for i,a in enumerate(boats):
                cells=row[i*width:(i+1)*width]
                if a>=b:
                    if any(cells): raise ValueError('Unexpected trio empty column')
                    continue
                if first and cells[0]!=b: raise ValueError('Invalid trio second key')
                if cells[-2]!=c: raise ValueError('Invalid trio third key')
                put(values,a+'-'+b+'-'+c,cells[-1])
        verify('trio',values,['-'.join(x) for x in combinations(boats,3)],'0.0')
    elif page=='odds3t':
        values={}
        if page=='odds3t':
            groups=[[(b,[c for c in boats if c not in (a,b)]) for b in boats if b!=a] for a in boats]
        else:
            groups=[[(b,[c for c in boats if c>b]) for b in boats if a<b<'6'] for a in boats]
        plans=[]
        for g in groups:
            plans.append([(b,c,j==0) for b,cs in g for j,c in enumerate(cs)])
        count=max(map(len,plans))
        body=rows[start:start+count]
        if len(body)!=count: raise ValueError('Incomplete triple table')
        for j,row in enumerate(body):
            cursor=0
            for a,plan in zip(boats,plans):
                if j>=len(plan):
                    # Empty columns have two cells, plus the second-place cell
                    # at the start of a visible row group.
                    continue
                b,c,first=plan[j]
                if first:
                    if cursor>=len(row) or row[cursor]!=b: raise ValueError('Invalid second key')
                    cursor+=1
                if cursor+1>=len(row) or row[cursor]!=c: raise ValueError('Invalid third key')
                put(values,a+'-'+b+'-'+c,row[cursor+1])
                cursor+=2
            if any(row[cursor:]): raise ValueError('Unexpected trailing cells')
        kind='trifecta' if page=='odds3t' else 'trio'
        expected=permutations(boats,3) if page=='odds3t' else combinations(boats,3)
        verify(kind,values,['-'.join(x) for x in expected],'0.0')
    return result

def parse_zero(html,page,observed=None):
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
            if observed is not None: observed[kind]={r[0]:r[2] for r in body}
            result[kind]=[r[0] for r in body if r[2]==zero]
    elif page=="odds2tf":
        headers=[i for i,r in enumerate(rows) if len(r)==12 and r[::2]==list('123456')]
        if len(headers)!=2:
            raise ValueError('Unexpected quinella table')
        body=rows[headers[1]+1:headers[1]+6]
        if len(body)!=5 or any(len(r)!=12 for r in body):
            raise ValueError('Incomplete quinella table')
        result.update(parse_multi(rows,page,observed))
        result['quinella']=[]
        if observed is not None: observed['quinella']={}
        for n,row in enumerate(body,2):
            for i in range(6):
                b,v=row[2*i:2*i+2]
                if i+1<n:
                    if b!=str(n):
                        raise ValueError('Unexpected quinella key')
                    if observed is not None: observed['quinella'][f'{i+1}-{b}']=v
                    if v=='0.0':
                        result['quinella'].append(f'{i+1}-{b}')
    elif page in ('odds3t','odds3f','oddsk'):
        result.update(parse_multi(rows,page,observed))
    else:
        raise ValueError('Unsupported page')
    return result

def fetch_zero(day,venue,race,kinds):
    day=date.fromisoformat(day)
    result={}
    sources={}
    observed={}
    observed_at={}
    for page,types in [('oddstf',{'win','place'}),('odds2tf',{'quinella','exacta'}),('oddsk',{'quinella_place'}),('odds3f',{'trio'}),('odds3t',{'trifecta'})]:
        if not types.intersection(kinds):
            continue
        url=f'https://www.boatrace.jp/owpc/pc/race/{page}?rno={race}&jcd={venue:02d}&hd={day:%Y%m%d}'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabSchedule/1.0'}),timeout=20) as response:
            result.update(parse_zero(response.read().decode('utf-8'),page,observed))
        sources[page]=url
        observed_at.update({kind:datetime.now(timezone.utc).isoformat() for kind in types if kind in observed})
    return {'zero_odds':result,'sources':sources,'observed':observed,'observed_at':observed_at}

def build_supplement(missing,evidence):
    """Separate observations; never overwrite the original odds snapshot."""
    result={}
    for kind,keys in missing.items():
        for key in keys:
            raw=evidence.get('observed',{}).get(kind,{}).get(key)
            stamp=evidence.get('observed_at',{}).get(kind)
            if not isinstance(raw,str) or not stamp:
                continue
            entry={'raw':raw,'observed_at':stamp,'source':'boatrace.jp'}
            if raw=='欠場':
                entry['status']='withdrawn'
            elif raw==('0.0-0.0' if kind in ('place','quinella_place') else '0.0'):
                entry['status']='zero_display'
            else:
                pattern=r'([0-9]+(?:\.[0-9]+)?)-([0-9]+(?:\.[0-9]+)?)' if kind in ('place','quinella_place') else r'([0-9]+(?:\.[0-9]+)?)'
                match=re.fullmatch(pattern,raw)
                if not match: continue
                lo=float(match[1])
                hi=float(match[2]) if len(match.groups())==2 else lo
                if not 0<lo<=hi<float('inf'): continue
                entry.update(status='numeric',lower=lo,upper=hi)
            result.setdefault(kind,{})[key]=entry
    return result


def confirmed_withdrawals(values):
    """Require a complete trifecta matrix and consistent explicit withdrawal markers.
    Zero or blank values alone are never evidence of withdrawal.
    """
    from itertools import permutations
    boats=set("123456")
    expected={"-".join(p) for p in permutations(sorted(boats),3)}
    if set(values)!=expected:
        raise ValueError("Incomplete withdrawal evidence")
    marked={k for k,v in values.items() if v=="欠場"}
    if not marked:
        return []
    withdrawn={b for b in boats if all(k in marked for k in expected if b in k.split("-"))}
    if not withdrawn or len(boats-withdrawn)<3:
        raise ValueError("Ambiguous withdrawal evidence")
    if marked!={k for k in expected if withdrawn.intersection(k.split("-"))}:
        raise ValueError("Inconsistent withdrawal evidence")
    return sorted(map(int,withdrawn))
