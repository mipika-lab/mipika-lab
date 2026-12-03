"""Attach separately identified, unreviewed original exhibition candidates in development previews."""
import datetime as dt
from urllib.request import Request,urlopen
from build_live_schedule_v2 import JST
from extract_amagasaki_original_v2 import extract_candidates

def collect(day,race,venue=13):
    day=dt.date.fromisoformat(day).isoformat()
    if type(race) is not int or not 1<=race<=12:raise ValueError('Invalid race')
    if venue==12:
        from extract_suminoe_original_v2 import extract
        url=f'https://www.boatrace-suminoe.jp/asp/kyogi/12/sp/yoso05{race:02d}.htm'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabExhibitionPreview/1.0'}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError('Unexpected redirect')
            raw=res.read(2000001)
        if len(raw)>2000000:raise ValueError('Large response')
        return extract(raw,day,race,url,dt.datetime.now(JST).isoformat())
    if venue==18:
        from extract_tokuyama_original_preview_v2 import extract
        from build_original_exhibition_v2 import build_original_exhibition
        url=f'https://www.boatrace-tokuyama.jp/tenji-keisoku/m/?day={day.replace("-","")}&race={race}'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabExhibitionPreview/1.0'}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError('Unexpected or insecure redirect')
            raw=res.read(2000001)
        if len(raw)>2000000:raise ValueError('Large response')
        return build_original_exhibition(day,venue,race,extract(raw,day.replace("-",""),race),url,dt.datetime.now(JST).isoformat())
    if venue!=13:raise ValueError('Unsupported venue')
    url=f'https://www.boatrace-amagasaki.jp/modules/yosou/group-cyokuzen.php?day={day.replace("-","")}&race={race}&kind=2&if=1'
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabExhibitionPreview/1.0'}),timeout=20) as res:
        if res.geturl()!=url:raise ValueError('Unexpected redirect')
        html=res.read().decode('utf-8',errors='strict')
    return extract_candidates(html,day,race,url,dt.datetime.now(JST).isoformat())

def attach_original_preview(snapshot,collector=collect):
    for race in snapshot['races']:
        race.pop('original_exhibition_candidate',None)
        race.pop('original_exhibition_status',None)
        if race['venue'] not in (12,13,18) or race['status']!='scheduled':continue
        try:
            d=collector(snapshot['date'],race['race']) if race['venue']==13 else collector(snapshot['date'],race['race'],race['venue'])
            if (d['date'],d['venue'],d['race'])!=(snapshot['date'],race['venue'],race['race']):raise ValueError('Identity mismatch')
            if d.get('reviewed') is not False or d.get('status') not in ('complete','partial'):raise ValueError('Invalid candidate status')
            race['original_exhibition_candidate']=d
            race['original_exhibition_status']='candidate_'+d['status']
        except Exception as e:
            race['original_exhibition_status']='unavailable'
            print('Original exhibition preview unavailable:',type(e).__name__)
    return snapshot
