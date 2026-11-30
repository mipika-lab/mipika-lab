"""Audit official page framing policy without bypassing it or claiming permission."""
import json,datetime as dt
from pathlib import Path
from urllib.request import urlopen,Request
from build_live_schedule_v2 import JST

def main():
    day=dt.datetime.now(JST).date().isoformat();hd=day.replace('-','')
    with urlopen(f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{hd}.json',timeout=30) as res:
        doc=json.load(res)
    rows=[]
    for vk,s in list(doc['programs']['stadiums'].items())[:3]:
        v=int(vk)
        if not 1<=v<=24:continue
        finished=[int(n) for n,r in s['races'].items() if (r.get('date'),r.get('stadium_number'),r.get('race_number'))==(day,v,int(n)) and any(x.get('place_number')==1 for x in (r.get('result') or {}).get('racers',{}).values())]
        targets=[('live',f'https://race.boatcast.jp/?jo={v:02d}')]
        if finished:
            n=max(finished)
            targets.extend([('exhibition',f'https://race.boatcast.jp/replay?jo={v:02d}&md=T&race={n}&ymd={hd}'),('result',f'https://race.boatcast.jp/replay?jo={v:02d}&race={n}&ymd={hd}')])
        for kind,url in targets:
            row=dict(venue=v,kind=kind,url=url,embed_permission_verified=False)
            try:
                with urlopen(Request(url,headers={'User-Agent':'MipikaLabPolicyAudit/1.0'}),timeout=20) as res:
                    row.update(status=res.status,final_url=res.geturl(),x_frame_options=res.headers.get_all('X-Frame-Options',[]),content_security_policy=res.headers.get_all('Content-Security-Policy',[]))
                row['frame_ancestors']=[part.strip() for policy in row['content_security_policy'] for part in policy.split(';') if part.strip().lower().startswith('frame-ancestors ')]
                row['classification']='restrictive_header_present' if row['x_frame_options'] or row['frame_ancestors'] else 'no_header_evidence_of_permission'
            except Exception as e:row['error']=type(e).__name__
            rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    Path('video-embed-policy-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert rows and all(r.get('status')==200 for r in rows),'Policy evidence incomplete'
if __name__=='__main__':main()
