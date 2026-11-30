"""Discover missing completed target races; never overwrite the historical log."""
import argparse,datetime as dt,json,time
from pathlib import Path
from urllib.request import urlopen
from extract_analysis_targets_v2 import extract
from enrich_analysis_targets_v2 import reconcile,BASE
def scan(doc,day,known):
    rows=[]
    for vk,s in doc['programs']['stadiums'].items():
        for nk,r in s['races'].items():
            v,n=int(vk),int(nk)
            own=[x for x in r.get('racers',{}).values() if x.get('number')==5264]
            if not own:continue
            if (day,v,n) in known:continue
            result=r.get('result') or {}
            fin=[x for x in (result.get('racers') or {}).values() if x.get('number')==5264]
            row=dict(date=day,venue=v,race=n,source_url=f'{BASE}/{day[:4]}/{day.replace("-","")}.json')
            if len(own)!=1 or len(fin)!=1 or (r.get('date'),r.get('stadium_number'),r.get('race_number'))!=(day,v,n):
                rows.append(dict(row,status='review',reason='missing or inconsistent identity/result'));continue
            f=fin[0];code=f.get('place_number');course=f.get('course_number')
            label={14:'F',10:'落水',9:'転覆'}.get(code,str(code))
            if type(course) is not int or not 1<=course<=6:
                rows.append(dict(row,status='review',reason='course unavailable'));continue
            rows.append(reconcile(dict(row,course=course,finish=label),doc))
    return rows
def main():
    old=extract(Path('index.html').read_text(encoding='utf-8'))
    assert not old['unresolved'],'Existing log has unresolved identities'
    known={(r['date'],r['venue'],r['race']) for r in old['races']}
    p=argparse.ArgumentParser()
    p.add_argument('--start',type=dt.date.fromisoformat,default=dt.date(2026,10,25))
    p.add_argument('--end',type=dt.date.fromisoformat,default=dt.date(2026,11,29))
    p.add_argument('--daily-preview',action='store_true')
    args=p.parse_args()
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    start,end=(today-dt.timedelta(days=2),today-dt.timedelta(days=1)) if args.daily_preview else (args.start,args.end)
    if start>end or end>=today or (end-start).days>366:
        raise ValueError('Invalid completed-day range')
    rows=[];days=[]
    while start<=end:
        day=start.isoformat();url=f'{BASE}/{day[:4]}/{day.replace("-","")}.json'
        try:
            with urlopen(url,timeout=25) as res:doc=json.load(res)
            found=scan(doc,day,known);rows.extend(found);days.append(dict(date=day,status='scanned',candidates=len(found)))
        except Exception as e:days.append(dict(date=day,status='review',error=str(e)))
        print(days[-1],flush=True);start+=dt.timedelta(days=1);time.sleep(1)
    Path('missing-races-preview.json').write_text(json.dumps(dict(source='BoatraceOpenAPI (unofficial)',days=days,races=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    keys=[(r['date'],r['venue'],r['race']) for r in rows]
    assert len(keys)==len(set(keys)) and not set(keys)&known,'Duplicate race candidate'
    print('Candidates:',len(rows),'review:',sum(r['status']=='review' for r in rows))
    assert all(d['status']=='scanned' for d in days),'Incomplete date coverage'
if __name__=='__main__':main()
