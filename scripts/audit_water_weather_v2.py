"""Audit historical official weather panels; preserve observation race identity."""
import json
from pathlib import Path
from urllib.request import Request,urlopen
from extract_water_weather_v2 import parse_weather

def main():
    report=[]
    for day,venue,race in [('20260104',13,2),('20260106',13,3),('20260123',3,11)]:
        url=f'https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd={day}&jcd={venue:02d}&rno={race}'
        item=dict(date=day,venue=venue,requested_race=race,url=url)
        try:
            with urlopen(Request(url,headers={'User-Agent':'MipikaLabWeatherAudit/1.0'}),timeout=30) as res:
                html=res.read().decode('utf-8')
            d=parse_weather(html)
            assert d is not None,'Missing weather panel'
            assert 1<=d['observation_race']<=race,'Unexpected observation race'
            item.update(status='pass',data=d)
        except Exception as e:
            item.update(status='error',error=str(e))
        report.append(item)
        print(json.dumps(item,ensure_ascii=False),flush=True)
    Path('water-weather-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    assert all(r['status']=='pass' for r in report)
if __name__=='__main__':main()
