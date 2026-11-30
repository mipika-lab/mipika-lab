"""Inventory weather fields for all logged races without certifying unreviewed measurements."""
import json,time
from collections import Counter
from pathlib import Path
from urllib.request import Request,urlopen
from extract_analysis_targets_v2 import extract
from enrich_analysis_targets_v2 import reconcile

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))
    assert not targets['unresolved'],'Unresolved race identifiers'
    docs={};report=[]
    for t in targets['races']:
        day=t['date'];url=f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{day.replace("-","")}.json'
        if day not in docs:
            try:
                with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistoricalAudit/1.0'}),timeout=30) as res:docs[day]=json.load(res)
            except Exception:docs[day]=None
            time.sleep(1)
        row=dict(date=day,venue=t['venue'],race=t['race'],course=t['course'],finish=t['finish'],source_url=url,weather_observation_verified=False)
        if docs[day] is None:
            row['status']='source_unavailable'
        else:
            matched=reconcile(t,docs[day])
            row['status']=matched['status']
            if row['status'] in ('matched','matched_special'):
                result=docs[day]['programs']['stadiums'][str(t['venue'])]['races'][str(t['race'])]['result']
                row['result_weather_fields']={k:v for k,v in result.items() if any(s in k.lower() for s in ('wind','weather','temperature','wave','water')) and k!='racers'}
        report.append(row)
    counts=Counter(r['status'] for r in report)
    fields=Counter(k for r in report for k,v in r.get('result_weather_fields',{}).items() if v is not None)
    out=dict(total=len(report),status_counts=dict(counts),field_coverage=dict(fields),races=report)
    Path('historical-weather-full-review.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in out.items() if k!='races'},ensure_ascii=False,indent=2))
    assert len(report)==179,'Historical baseline changed; review scope'
    assert counts['matched']==175 and counts['matched_special']==4,'Historical result reconciliation incomplete'
    assert all(r.get('result_weather_fields') for r in report if r['status']=='matched'),'Missing normal-race weather fields'
if __name__=='__main__':main()
