"""Extract Tokuyama evidence only; HTTP transport is not publication-grade."""
import re,datetime as dt
from bs4 import BeautifulSoup
def extract(raw,day,race):
    s=BeautifulSoup(raw,'html.parser')
    date=dt.datetime.strptime(day,'%Y%m%d')
    label=f'{date.year}年{date.month}月{date.day}日'
    if len([p for p in s.find_all('p') if p.get_text(strip=True)==label])!=1:raise ValueError('Date identity mismatch')
    if len([p for p in s.find_all('p') if re.match(r'^'+str(race)+r'R\s',p.get_text())])!=1:raise ValueError('Race heading mismatch')
    if '徳山独自計測値' not in s.get_text():raise ValueError('Source label missing')
    rows=[]
    for a in s.select('a[accesskey][id][name]'):
        b=a.get('id')
        if b not in '123456' or len(b)!=1 or a.get_attribute_list('accesskey')!=[b] or a.get('name')!=b or a.get('href')!='#'+b:raise ValueError('Boat identity mismatch')
        img=a.find('img')
        if not img or img.get('src')!=f'images/mb_tenjidata_no{b}.gif':raise ValueError('Boat image mismatch')
        block=a.find_parent('div')
        row={'boat':int(b)}
        for label,k in [('一周','lap_time'),('まわり足','turn_time')]:
            values=[x.get_text(strip=True).split('：',1)[1] for x in block.find_all('span',recursive=False) if x.get_text(strip=True).startswith(label+'：')]
            if len(values)!=1:raise ValueError('Measurement label mismatch')
            val=values[0]
            if val=='-':row[k]=None
            elif re.fullmatch(r'\d{1,2}\.\d{2}',val) and float(val)>0:row[k]=float(val)
            else:raise ValueError('Invalid measurement')
        rows.append(row)
    if sorted(r['boat'] for r in rows)!=list(range(1,7)):raise ValueError('Incomplete or duplicate boats')
    return sorted(rows,key=lambda r:r['boat'])
