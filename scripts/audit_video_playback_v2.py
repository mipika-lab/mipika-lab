"""Observe actual HTML video time progression on official pages, without extracting streams."""
import datetime as dt,json,sys,re
from urllib.parse import urlsplit
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
from build_live_schedule_v2 import JST

def targets(kind):
    day=dt.datetime.now(JST).date().isoformat()
    hd=day.replace('-','')
    with urlopen(f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{hd}.json',timeout=30) as r:doc=json.load(r)
    out=[]
    for vk,s in doc['programs']['stadiums'].items():
        v=int(vk)
        if not 1<=v<=24:continue
        races=[(int(n),r) for n,r in s['races'].items() if (r.get('date'),r.get('stadium_number'),r.get('race_number'))==(day,v,int(n))]
        finished=[n for n,r in races if any(x.get('place_number')==1 for x in (r.get('result') or {}).get('racers',{}).values())]
        if not races:continue
        if kind=='live' and finished and len(finished)<len(races):out.append(dict(venue=v,date=day,url=f'https://race.boatcast.jp/?jo={v:02d}'))
        elif kind!='live' and finished:
            n=max(finished)
            md='&md=T' if kind=='exhibition' else ''
            out.append(dict(venue=v,date=day,race=n,url=f'https://race.boatcast.jp/replay?jo={v:02d}{md}&race={n}&ymd={hd}'))
    return out[:3]

def sample(page):
    rows=[]
    for fi,frame in enumerate(page.frames):
        try:
            for i,v in enumerate(frame.locator('video').evaluate_all('(els)=>els.map(v=>({time:v.currentTime,paused:v.paused,ready:v.readyState,ended:v.ended,error:v.error?.code??null,decoded:v.getVideoPlaybackQuality?.().totalVideoFrames??null}))')):
                rows.append(dict(v,frame=fi,video=i,frame_url=frame.url.split('?')[0]))
        except Exception:continue
    return rows

def main():
    kind=sys.argv[1]
    out=Path('playback-'+kind);out.mkdir(exist_ok=True)
    report=[]
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for t in targets(kind):
            row=dict(t,kind=kind,playback_observed=False,identity_verified=False)
            page=browser.new_page(viewport={'width':390,'height':844})
            failures=[]; console=[]; responses=[]
            def origin(url):
                u=urlsplit(url)
                return u.scheme+'://'+u.netloc
            page.on('requestfailed',lambda r:failures.append(dict(origin=origin(r.url),type=r.resource_type,error=r.failure)))
            page.on('response',lambda r:responses.append(dict(origin=origin(r.url),status=r.status,type=r.request.resource_type)) if r.status>=400 else None)
            page.on('console',lambda m:console.append(dict(type=m.type,text=re.sub(r'https?://[^\s]+','[url]',m.text)[:300])) if m.type=='error' else None)
            try:
                res=page.goto(t['url'],wait_until='domcontentloaded',timeout=30000)
                row['http_status']=res.status if res else None
                row['final_url']=page.url
                page.wait_for_timeout(3000)
                row['codec_support']=page.evaluate("""()=>{const v=document.createElement('video');return {h264:v.canPlayType('video/mp4; codecs="avc1.42E01E"'),aac:v.canPlayType('audio/mp4; codecs="mp4a.40.2"'),hls:v.canPlayType('application/vnd.apple.mpegurl'),webm:v.canPlayType('video/webm; codecs="vp9"')}}""")
                row['cookie_action']='not_found'
                for frame in page.frames:
                    buttons=frame.get_by_role('button',name=re.compile(r'^(すべて(のCookieを)?(同意|許可|承諾)(する)?|同意する|同意|Accept all|Accept all cookies|Allow all cookies)$',re.I))
                    try:
                        if buttons.count() and buttons.first.is_visible():
                            buttons.first.click(timeout=3000)
                            row['cookie_action']='clicked'
                            break
                    except Exception:
                        row['cookie_action']='click_failed'
                if row['cookie_action']=='clicked':
                    page.reload(wait_until='domcontentloaded',timeout=30000)
                    page.wait_for_timeout(3000)
                row['player_actions']=[]
                for frame in page.frames:
                    try:
                        controls=frame.get_by_role('button',name=re.compile(r'^(再生|Play|Play video)$',re.I))
                        if controls.count() and controls.first.is_visible():
                            controls.first.click(timeout=1500)
                            row['player_actions'].append('play_button')
                            continue
                        videos=frame.locator('video')
                        if videos.count():
                            videos.first.click(timeout=1500)
                            row['player_actions'].append('video_click')
                    except Exception:
                        pass
                page.wait_for_timeout(2000)
                first=sample(page)
                page.wait_for_timeout(5000)
                second=sample(page)
                row.update(first=first,second=second)
                for x in first:
                    for y in second:
                        if (x['frame'],x['video'],x['frame_url'])==(y['frame'],y['video'],y['frame_url']) and y['time']-x['time']>=2 and not y['paused'] and y['ready']>=2 and y['error'] is None and x['decoded'] is not None and y['decoded'] is not None and y['decoded']>x['decoded']:
                            row['playback_observed']=True
                row['page_text']=page.locator('body').inner_text(timeout=5000)[:1500]
                page.screenshot(path=str(out/f"{t['venue']:02d}.png"))
            except Exception as e:row['error']=str(e)
            finally:
                row.update(network_failures=failures[:50],http_errors=responses[:50],console_errors=console[:30])
                page.close()
            report.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        browser.close()
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report,'No eligible current race targets'
    assert any(r['playback_observed'] for r in report),'No advancing decoded video observed; inspect evidence'
    print('Playback observed on at least one page; exact race content and embed permission not verified.')
if __name__=='__main__':main()
,re.I))
                    try:
                        if buttons.count() and buttons.first.is_visible():
                            buttons.first.click(timeout=3000)
                            row['cookie_action']='clicked'
                            break
                    except Exception as e:row['cookie_action']='click_failed'
                if row['cookie_action']=='clicked':
                    page.reload(wait_until='domcontentloaded',timeout=30000)
                    page.wait_for_timeout(3000)
                row['player_actions']=[]
                # Ordinary player controls only. Do not bypass authentication or embed restrictions.
                for frame in page.frames:
                    try:
                        videos=frame.locator('video')
                        if videos.count():
                            videos.first.click(timeout=1500)
                    except Exception:pass
                page.wait_for_timeout(2000)
                first=sample(page)
                page.wait_for_timeout(5000)
                second=sample(page)
                row.update(first=first,second=second)
                for x in first:
                    for y in second:
                        if (x['frame'],x['video'],x['frame_url'])==(y['frame'],y['video'],y['frame_url']) and y['time']-x['time']>=2 and not y['paused'] and y['ready']>=2 and y['error'] is None and x['decoded'] is not None and y['decoded'] is not None and y['decoded']>x['decoded']:
                            row['playback_observed']=True
                row['page_text']=page.locator('body').inner_text(timeout=5000)[:1500]
                page.screenshot(path=str(out/f"{t['venue']:02d}.png"))
            except Exception as e:row['error']=str(e)
            finally:page.close()
            report.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        browser.close()
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report,'No eligible current race targets'
    assert any(r['playback_observed'] for r in report),'No advancing decoded video observed; inspect evidence'
    print('Playback observed on at least one page; exact race content and embed permission not verified.')
if __name__=='__main__':main()
,re.I))
                        if controls.count() and controls.first.is_visible():
                            controls.first.click(timeout=1500)
                            row['player_actions'].append('play_button')
                            continue
                        videos=frame.locator('video')
                        if videos.count():
                            videos.first.click(timeout=1500)
                    except Exception:pass
                page.wait_for_timeout(2000)
                first=sample(page)
                page.wait_for_timeout(5000)
                second=sample(page)
                row.update(first=first,second=second)
                for x in first:
                    for y in second:
                        if (x['frame'],x['video'],x['frame_url'])==(y['frame'],y['video'],y['frame_url']) and y['time']-x['time']>=2 and not y['paused'] and y['ready']>=2 and y['error'] is None and x['decoded'] is not None and y['decoded'] is not None and y['decoded']>x['decoded']:
                            row['playback_observed']=True
                row['page_text']=page.locator('body').inner_text(timeout=5000)[:1500]
                page.screenshot(path=str(out/f"{t['venue']:02d}.png"))
            except Exception as e:row['error']=str(e)
            finally:page.close()
            report.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        browser.close()
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report,'No eligible current race targets'
    assert any(r['playback_observed'] for r in report),'No advancing decoded video observed; inspect evidence'
    print('Playback observed on at least one page; exact race content and embed permission not verified.')
if __name__=='__main__':main()
,re.I))
                    try:
                        if buttons.count() and buttons.first.is_visible():
                            buttons.first.click(timeout=3000)
                            row['cookie_action']='clicked'
                            break
                    except Exception as e:row['cookie_action']='click_failed'
                if row['cookie_action']=='clicked':
                    page.reload(wait_until='domcontentloaded',timeout=30000)
                    page.wait_for_timeout(3000)
                row['player_actions']=[]
                # Ordinary player controls only. Do not bypass authentication or embed restrictions.
                for frame in page.frames:
                    try:
                        videos=frame.locator('video')
                        if videos.count():
                            videos.first.click(timeout=1500)
                    except Exception:pass
                page.wait_for_timeout(2000)
                first=sample(page)
                page.wait_for_timeout(5000)
                second=sample(page)
                row.update(first=first,second=second)
                for x in first:
                    for y in second:
                        if (x['frame'],x['video'],x['frame_url'])==(y['frame'],y['video'],y['frame_url']) and y['time']-x['time']>=2 and not y['paused'] and y['ready']>=2 and y['error'] is None and x['decoded'] is not None and y['decoded'] is not None and y['decoded']>x['decoded']:
                            row['playback_observed']=True
                row['page_text']=page.locator('body').inner_text(timeout=5000)[:1500]
                page.screenshot(path=str(out/f"{t['venue']:02d}.png"))
            except Exception as e:row['error']=str(e)
            finally:page.close()
            report.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        browser.close()
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report,'No eligible current race targets'
    assert any(r['playback_observed'] for r in report),'No advancing decoded video observed; inspect evidence'
    print('Playback observed on at least one page; exact race content and embed permission not verified.')
if __name__=='__main__':main()
