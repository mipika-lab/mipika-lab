"""Inventory official wind and orientation pairs; do not infer direction."""
import json,time
from pathlib import Path
from urllib.request import urlopen
from extract_analysis_targets_v2 import extract
from extract_water_weather_v2 import parse_weather
from audit_result_weather_official_v2 import RaceIdentity
def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))['races']
    selected={}
    for t in targets:
        if str(t['finish']) in ('1','2','3','4','5','6'):
            selected.setdefault(t['venue'],t)
    rows=[]
    for v,t in sorted(selected.items()):
        day=t['date'];n=t['race'];hd=day.replace('-','')
        url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={hd}&jcd={v:02d}&rno={n}'
        row=dict(venue=v,date=day,race=n,source_url=url)
        try:
            with urlopen(url,timeout=25) as r:
                if r.geturl()!=url:raise ValueError('Redirect')
                html=r.read().decode('utf-8')
            p=RaceIdentity();p.feed(html)
            if p.selected!=[dict(rno=[str(n)],jcd=[f'{v:02d}'],hd=[hd])]:raise ValueError('Identity mismatch')
            w=parse_weather(html,result_race=n)
            if not w:raise ValueError('Weather missing')
            row.update(w)
        except Exception as e:row['error']=str(e)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
        time.sleep(1)
    Path('wind-pair-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert rows and all('error' not in r for r in rows)
    assert any(r.get('wind_icon_code') and r.get('orientation_icon_code') for r in rows)
if __name__=='__main__':main()
