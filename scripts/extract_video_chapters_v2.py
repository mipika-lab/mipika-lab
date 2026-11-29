"""Extract candidate race segments from explicitly labelled publisher chapters.

Candidates are NOT reviewed footage; never mark them reviewed automatically.
"""
import re
import unicodedata

STAMP=re.compile(r'^\s*(\d{1,3}:\d{2}(?::\d{2})?)\s+(.+?)\s*$')
LABEL=re.compile(r'^(?:第\s*)?(1[0-2]|[1-9])\s*(?:R|レース)\s*[：:・|\-]?\s*(展示|展示航走|スタート展示・周回展示|本番|レース本番)$',re.I)

def seconds(value):
    parts=list(map(int,value.split(':')))
    if any(n>=60 for n in parts[1:]): raise ValueError('Invalid chapter timestamp')
    return sum(n*60**i for i,n in enumerate(reversed(parts)))

def extract_candidates(description,duration_seconds):
    if not isinstance(description,str) or type(duration_seconds) is not int or duration_seconds<=0:
        raise ValueError('Invalid archive metadata')
    chapters=[]
    for line in unicodedata.normalize('NFKC',description).splitlines():
        match=STAMP.fullmatch(line)
        if not match: continue
        start=seconds(match[1])
        if start>=duration_seconds or (chapters and start<=chapters[-1][0]):
            raise ValueError('Unordered, duplicate or out-of-range chapters')
        chapters.append((start,match[2]))
    if len(chapters)<3 or chapters[0][0]!=0:
        return []
    if any(b[0]-a[0]<10 for a,b in zip(chapters,chapters[1:])) or duration_seconds-chapters[-1][0]<10:
        return []
    rows=[]
    seen=set()
    for i,(start,label) in enumerate(chapters):
        match=LABEL.fullmatch(label)
        if not match: continue
        race=int(match[1])
        mode='exhibition' if '展示' in match[2] else 'race'
        key=(race,mode)
        if key in seen: raise ValueError('Ambiguous repeated race chapter')
        seen.add(key)
        end=chapters[i+1][0] if i+1<len(chapters) else duration_seconds
        rows.append(dict(race=race,mode=mode,start=start,end=end,reviewed=False,source='publisher_description'))
    for race in range(1,13):
        pair={r['mode']:r for r in rows if r['race']==race}
        if len(pair)==2 and pair['exhibition']['end']>pair['race']['start']:
            raise ValueError('Reversed exhibition and race order')
    return rows
