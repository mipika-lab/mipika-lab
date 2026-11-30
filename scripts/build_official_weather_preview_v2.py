"""Build a read-only historical weather preview from official result pages."""
import json,time
from pathlib import Path
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
from extract_analysis_targets_v2 import extract
from audit_result_weather_official_v2 import RaceIdentity
from extract_water_weather_v2 import parse_weather
from build_weather_condition_stats_v2 import summarize

def collect(t):
    day=t['date'];v=t['venue'];n=t['race']
    url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace("-","")}&jcd={v:02d}&rno={n}'
    row=dict(date=day,venue=v,race=n,finish=int(t['finish']),source_url=url,verified=False)
    try:
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistoricalWeather/1.0'}),timeout=25) as res:
            if res.geturl()!=url:raise ValueError('Unexpected redirect')
            html=res.read().decode('utf-8')
        identity=RaceIdentity();identity.feed(html)
        if identity.selected!=[{'rno':[str(n)],'jcd':[f'{v:02d}'],'hd':[day.replace('-','')]}]:
            raise ValueError('Race identity mismatch')
        w=parse_weather(html,result_race=n)
        if not w or w['observation_race']!=n:raise ValueError('Missing result weather')
        row.update(w,verified=True,weather_observation_verified=True,relative_wind='calm' if w['wind_speed_mps']==0 else None)
    except Exception as e:
        row['error']=str(e)
    finally:time.sleep(1)
    return row

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))
    assert not targets['unresolved']
    normal=[t for t in targets['races'] if str(t['finish']) in ('1','2','3','4','5','6')]
    assert len(targets['races'])==179 and len(normal)==175
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(collect,normal))
    report=Path('weather-preview')
    report.mkdir(exist_ok=True)
    (report/'official-weather-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    passed=sum(r['verified'] for r in rows)
    print(f'Official result weather coverage: {passed}/{len(normal)}',flush=True)
    assert passed==len(normal),'Incomplete official weather; review artifact'
    groups=summarize(rows)
    assert sum(g['starts'] for g in groups if g['dimension']=='wind_speed')==len(normal)
    dest=report/'data'/'weather-condition-analysis-v2.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(dict(schema_version=1,normal_total=len(normal),groups=groups,source_note='Official result weather matched to existing research log; wind direction not inferred'),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
