"""Enrich research log from unofficial BoatraceOpenAPI; never overwrite original records."""
import json
import time
from pathlib import Path
from urllib.request import Request,urlopen
from extract_analysis_targets_v2 import extract

BASE='https://boatraceopenapi.github.io/api/v1'
def reconcile(target,doc):
    out=dict(target)
    def review(reason):
        return {**out,'status':'review','reason':reason}
    try:
        race=doc['programs']['stadiums'][str(target['venue'])]['races'][str(target['race'])]
        result=race['result']
        if (result['date'],result['stadium_number'],result['race_number'])!=(target['date'],target['venue'],target['race']):
            return review('identity mismatch')
        racers=list(result['racers'].values())
        own=[r for r in racers if r.get('number')==5264]
        if len(own)!=1 or own[0].get('course_number')!=target['course']:
            return review('racer or course mismatch')
        ids=[r.get('number') for r in racers]
        out['field_racer_ids']=sorted(ids) if len(ids)==6 and all(type(i) is int and i>0 for i in ids) and len(set(ids))==6 else None
        out['source_finish']=own[0].get('place_number')
        out['source_racer']=own[0].get('number')
        special={'F':14,'落水':10,'転覆':9}
        if target['finish'] in special:
            if type(out['source_finish']) is int and out['source_finish']==special[target['finish']]:
                return {**out,'status':'matched_special','analysis_eligible':False}
            return review('special finish code mismatch')
        if str(target['finish']) not in ('1','2','3','4','5','6') or str(own[0].get('place_number'))!=str(target['finish']):
            return review('finish mismatch or special finish')
        winners=[r for r in racers if r.get('place_number')==1]
        if len(winners)!=1:
            return review('missing winner or dead heat')
        w=winners[0]
        if w.get('course_number') not in range(1,7) or w.get('entry_number') not in range(1,7) or not isinstance(result.get('technique_number'),int):
            return review('missing winner metadata')
        if (w['number']==5264)!=(str(target['finish'])=='1'):
            return review('winner mismatch')
        return {**out,'winner_course':w['course_number'],'winner_entry':w['entry_number'],'winning_method_code':result['technique_number'],'status':'matched'}
    except (KeyError,TypeError,ValueError,AttributeError) as e:
        return review(str(e))

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))
    docs={}
    rows=[]
    for target in targets['races']:
        day=target['date'].replace('-','')
        url=f'{BASE}/{day[:4]}/{day}.json'
        if day not in docs:
            try:
                with urlopen(Request(url,headers={'User-Agent':'MipikaLabAnalysis/1.0'}),timeout=30) as response:
                    docs[day]=json.load(response)
            except Exception as e:
                docs[day]=None
                print('Fetch failed:',day,str(e))
            time.sleep(1)
        row=reconcile(target,docs[day]) if docs[day] is not None else {**target,'status':'review','reason':'source unavailable'}
        rows.append({**row,'source_url':url})
    output={'source':'BoatraceOpenAPI (unofficial)','races':rows,'unresolved_targets':targets['unresolved']}
    Path('analysis-enrichment-review.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Matched:',sum(r['status']=='matched' for r in rows),'/',len(rows))

if __name__=='__main__':
    main()
