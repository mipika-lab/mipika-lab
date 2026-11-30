"""Isolated browser integration audit using actual archived exhibition data."""
import datetime as dt
import json
import re
from pathlib import Path
from urllib.request import Request,urlopen
from playwright.sync_api import sync_playwright
from extract_analysis_targets_v2 import extract
from extract_exhibition_v2 import extract_exhibition
from collect_live_schedule_v2 import entries_from_program
from build_live_schedule_v2 import build_live_schedule,JST

def main():
    targets=extract(Path('index.html').read_text(encoding='utf-8'))['races']
    days=sorted({t['date'] for t in targets if str(t['finish']) in ('1','2','3','4','5','6')})
    snapshots=[]
    for day in (days[0],days[len(days)//2],days[-1]):
        compact=day.replace('-','')
        with urlopen(Request(f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{compact}.json',headers={'User-Agent':'MipikaLabBrowserAudit/1.0'}),timeout=45) as res:
            doc=json.load(res)
        snap=build_live_schedule(day,entries_from_program(doc,day),day+'T23:59:59+09:00')
        for r in snap['races']:
            if r['status']!='cancelled':
                r['exhibition']=extract_exhibition(doc,day,r['venue'],r['race'])
        snap['races']=[r for r in snap['races'] if r.get('exhibition') and r['exhibition']['status']=='complete']
        assert snap['races']
        snapshots.append(snap)
    out=Path('exhibition-browser-preview');out.mkdir(exist_ok=True)
    styles=''.join(re.findall(r'<style[^>]*>.*?</style>',Path('index.html').read_text(encoding='utf-8'),re.S))
    script=Path('v2-live-view.js').read_text(encoding='utf-8')
    checked=0
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (375,768,1280):
            for idx,original in enumerate(snapshots):
                # Replay archived records in an isolated mock clock; never publish as current data.
                snap=json.loads(json.dumps(original))
                day=snap['date']
                page=browser.new_page(viewport={'width':width,'height':900},timezone_id='Asia/Tokyo')
                page.clock.install(time=dt.datetime.fromisoformat(day+'T23:59:59+09:00'))
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.route('**/data/live_v2/*.json',lambda route:route.fulfill(json=snap))
                page.route('https://preview.invalid/',lambda route:route.fulfill(content_type='text/html',body='<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+styles+'</head><body><main><section id="v2-live-view"></section></main><script>'+script+'</script></body></html>'))
                page.goto('https://preview.invalid/')
                page.locator('.v2-exhibition-links table').first.wait_for()
                tables=page.locator('.v2-exhibition-links table')
                assert tables.count()==len(snap['races'])
                for i,r in enumerate(snap['races']):
                    table=tables.nth(i)
                    assert table.locator('tbody tr').count()==6
                    for row in r['exhibition']['rows']:
                        st=('F' if row['start_timing']<0 else '')+f"{abs(row['start_timing']):.2f}".removeprefix('0')
                        expected=[f"{row['exhibition_time']:.2f}",st,str(row['course']),f"{row['tilt']:.1f}"]
                        tr=table.locator('tbody tr').nth(row['boat']-1)
                        assert tr.locator('td').all_text_contents()==expected
                        if row['boat']==r['boat']: assert '登みひ果' in tr.get_attribute('aria-label')
                    assert table.locator('tbody tr').nth(4).locator('th').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(255, 223, 0)'
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errors,errors
                if width==375: page.screenshot(path=str(out/f'archive-{idx}-mobile.png'),full_page=True)
                page.close()
                checked+=1
        browser.close()
    print(f'Browser cases passed: {checked}/9')
    assert checked==9

if __name__=='__main__':main()
