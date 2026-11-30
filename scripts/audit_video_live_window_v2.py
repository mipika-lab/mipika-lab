"""Inspect current meeting video pages during racing; never claim playback from page load."""
import datetime as dt,json
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
from build_live_schedule_v2 import JST
def main():
    day=dt.datetime.now(JST).date().isoformat()
    hd=day.replace('-','')
    url=f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{hd}.json'
    with urlopen(url,timeout=30) as r:doc=json.load(r)
    stadiums=doc['programs']['stadiums']
    selected=[]
    for key,s in stadiums.items():
        venue=int(key)
        if not 1<=venue<=24:continue
        races=[(int(n),r) for n,r in s['races'].items() if (r.get('date'),r.get('stadium_number'),r.get('race_number'))==(day,venue,int(n))]
        if not races:continue
        finished=[n for n,r in races if any(x.get('place_number')==1 for x in (r.get('result') or {}).get('racers',{}).values())]
        selected.append((venue,max(finished) if finished else None))
    assert selected,'No current program venues'
    selected.sort(key=lambda x:(x[1] is None,x[0]))
    out=Path('video-live-window-preview');out.mkdir(exist_ok=True)
    rows=[]
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for venue,race in selected[:3]:
            jo=f'{venue:02d}'
            targets=[('live',f'https://race.boatcast.jp/?jo={jo}')]
            if race:
                targets.extend([('exhibition',f'https://race.boatcast.jp/replay?jo={jo}&md=T&race={race}&ymd={hd}'),('result',f'https://race.boatcast.jp/replay?jo={jo}&race={race}&ymd={hd}')])
            for kind,target in targets:
                row=dict(date=day,venue=venue,race=race if kind!='live' else None,kind=kind,url=target,playback_verified=False)
                page=browser.new_page(viewport={'width':390,'height':844})
                try:
                    response=page.goto(target,wait_until='domcontentloaded',timeout=30000)
                    page.wait_for_timeout(2500)
                    row.update(http_status=response.status if response else None,final_url=page.url,title=page.title(),body_excerpt=page.locator('body').inner_text(timeout=5000)[:1800],media=page.locator('video, iframe').evaluate_all('(els)=>els.map(e=>({tag:e.tagName,src:e.getAttribute("src"),readyState:e.readyState??null}))'))
                    page.screenshot(path=str(out/f'{jo}-{kind}.png'))
                except Exception as e:row['error']=str(e)
                finally:page.close()
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        browser.close()
    (out/'video-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert any(r['kind']=='live' and r.get('http_status')==200 for r in rows),'No live page reachable'
    print('Page evidence only; playback, race selection and embedding permissions remain unverified.')
if __name__=='__main__':main()
