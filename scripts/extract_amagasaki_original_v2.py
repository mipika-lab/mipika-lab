"""Conservative candidate extraction for original exhibition tables; never publish automatically."""
import re
import unicodedata
from build_original_exhibition_v2 import build_original_exhibition

def norm(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))

def extract_candidates(html,day,race,source_url,collected_at):
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(html,'html.parser')
    tabs=soup.select('.js-sub_tabs a[data-kind="2"]')
    if len(tabs)!=1 or tabs[0].get('data-day')!=day.replace('-','') or tabs[0].get('data-race')!=str(race):
        raise ValueError('Race identity mismatch')
    candidates=[]
    for table in soup.find_all('table'):
        rows=[]
        for tr in table.find_all('tr'):
            if tr.find_parent('table') is not table:continue
            cells=tr.find_all(['td','th'],recursive=False)
            if cells:
                rows.append([norm(c.get_text(' ',strip=True) or ' '.join(i.get('alt','') for i in c.find_all('img'))) for c in cells])
        # Official grouped header: six fixed columns and two measurement columns.
        if len(rows)>=3 and len(rows[0])==7 and rows[0][0]=='枠' and rows[0][-1]=='オリジナル展示データ' and rows[1]==['一周','まわり足']:
            boats=[int(row[0]) for row in rows[2:] if row and re.fullmatch('[1-6]',row[0])]
            if sorted(boats)!=list(range(1,7)):raise ValueError('Missing or duplicate boat identity')
            if any('表示するデータがありません' in row for row in rows[2:]):
                out=[dict(boat=b,lap_time=None,turn_time=None) for b in boats]
                candidates.append(out)
                continue
            rows=[rows[0][:-1]+rows[1]]+rows[2:]
        for i,header in enumerate(rows):
            indices=[]
            for names in (('艇番','枠','艇'),('1周','1周タイム','一周','一周タイム'),('まわり足','まわり足タイム','回り足','回り足タイム')):
                matches=[j for j,x in enumerate(header) if x in names]
                if len(matches)!=1:break
                indices.append(matches[0])
            if len(indices)!=3:continue
            out=[]
            for row in rows[i+1:]:
                if len(row)!=len(header):continue
                b=row[indices[0]]
                if not re.fullmatch('[1-6]',b):continue
                def value(x):
                    if x in ('','-','--','—','-.--','未計測'):return None
                    if not re.fullmatch(r'\d{1,2}\.\d{2}',x):raise ValueError('Unexpected measurement format')
                    return float(x)
                out.append(dict(boat=int(b),lap_time=value(row[indices[1]]),turn_time=value(row[indices[2]])))
            if out:candidates.append(out)
    if len(candidates)!=1:raise ValueError('Measurement table layout not uniquely identified')
    return build_original_exhibition(day,13,race,candidates[0],source_url,collected_at)
