"""Audit result-only weather fields; never substitute beforeinfo observations."""
import json
import time
from pathlib import Path
from urllib.request import Request,urlopen
from extract_analysis_targets_v2 import extract
from enrich_analysis_targets_v2 import reconcile

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))['races']
    normal=[r for r in targets if str(r['finish']) in ('1','2','3','4','5','6')]
    days=sorted({r['date'] for r in normal})
    report=[]
    for day in (days[0],days[len(days)//2],days[-1]):
        url=f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{day.replace("-","")}.json'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistoricalAudit/1.0'}),timeout=30) as res:
            doc=json.load(res)
        for target in normal:
            if target['date']!=day:continue
            verified=reconcile(target,doc)
            assert verified['status']=='matched',verified
            result=doc['programs']['stadiums'][str(target['venue'])]['races'][str(target['race'])]['result']
            fields={k:v for k,v in result.items() if any(s in k.lower() for s in ('wind','weather','temperature','wave','water')) and k!='racers'}
            report.append(dict(date=day,venue=target['venue'],race=target['race'],finish=int(target['finish']),result_matched=True,source_url=url,result_weather_fields=fields,weather_observation_verified=False))
        time.sleep(1)
    Path('historical-weather-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for row in report:print(json.dumps(row,ensure_ascii=False))
    assert report and all(r['result_weather_fields'] for r in report),'No result weather fields; inspect source'
if __name__=='__main__':main()
