"""Inspect official result weather panels independently of archive field names."""
import json,time
from pathlib import Path
from urllib.request import Request,urlopen
from extract_analysis_targets_v2 import extract
from extract_water_weather_v2 import parse_weather

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))['races']
    normal=[t for t in targets if str(t['finish']) in ('1','2','3','4','5','6')]
    normal.sort(key=lambda t:(t['date'],t['venue'],t['race']))
    selected=normal[::max(1,len(normal)//8)][:8]
    report=[]
    for t in selected:
        day=t['date'];v=t['venue'];n=t['race']
        url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
        row=dict(date=day,venue=v,race=n,source_url=url)
        try:
            with urlopen(Request(url,headers={'User-Agent':'MipikaLabResultAudit/1.0'}),timeout=25) as res:
                html=res.read().decode('utf-8')
            Path(f'result-weather-{day}-{v}-{n}.html').write_text(html,encoding='utf-8')
            w=parse_weather(html)
            if not w or w['observation_race']!=n:raise ValueError('Result weather layout or observation identity needs review')
            row.update(status='candidate',weather=w)
        except Exception as e:row.update(status='review',error=str(e))
        report.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
        time.sleep(1)
    Path('official-result-weather-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert len(report)==8 and all(r['status']=='candidate' for r in report)
if __name__=='__main__':main()
