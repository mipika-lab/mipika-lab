import datetime as dt
from pathlib import Path
from playwright.sync_api import sync_playwright
DAY='2026-11-30'
NOW=dt.datetime.fromisoformat(DAY+'T12:00:00+09:00')
def main():
    js=Path('v2-live-view.js').read_text(encoding='utf-8')
    html='<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-live-view"></section><script>'+js+'</script></html>'
    cases=('valid','partial','unreviewed','stale','future','wrong_race','wrong_date','wrong_venue','duplicate','invalid_value','missing','other_venue','cancelled')
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (375,768,1280):
            for case in cases:
                d=dict(schema_version=1,date=DAY,venue=13,race=8,collected_at=NOW.isoformat(),reviewed=True,status='complete',rows=[dict(boat=i,lap_time=36.8+i/100,turn_time=11.3+i/100) for i in range(1,7)])
                r=dict(venue=13,race=8,boat=3,status='scheduled',deadline='12:30',original_exhibition_candidate=d)
                if case=='partial':d['status']='partial';d['rows'][0]['lap_time']=None
                if case=='unreviewed':d['reviewed']=False
                if case=='stale':d['collected_at']=(NOW-dt.timedelta(seconds=121)).isoformat()
                if case=='future':d['collected_at']=(NOW+dt.timedelta(seconds=60)).isoformat()
                if case=='wrong_race':d['race']=9
                if case=='wrong_date':d['date']='2026-11-29'
                if case=='wrong_venue':d['venue']=17
                if case=='duplicate':d['rows'][5]['boat']=1
                if case=='invalid_value':d['rows'][0]['lap_time']=-1
                if case=='missing':r.pop('original_exhibition_candidate')
                if case=='other_venue':r['venue']=17
                if case=='cancelled':r['status']='cancelled'
                snap=dict(schema_version=1,racer_id=5264,date=DAY,collected_at=NOW.isoformat(),races=[r])
                page=browser.new_page(viewport={'width':width,'height':900},timezone_id='Asia/Tokyo')
                page.clock.install(time=NOW)
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.route('https://preview.invalid/',lambda route:route.fulfill(content_type='text/html',body=html))
                page.route('**/data/live_v2/*.json',lambda route:route.fulfill(json=snap))
                page.goto('https://preview.invalid/')
                page.locator('.v2-live-race').wait_for()
                panel=page.locator('.v2-original-exhibition')
                if case in ('other_venue','cancelled'):
                    assert panel.count()==0
                elif case in ('valid','partial'):
                    assert panel.locator('tbody tr').count()==6
                    assert panel.locator('tbody tr').nth(2).evaluate('(e)=>e.style.fontWeight')=='bold'
                    assert panel.locator('tbody tr').nth(4).locator('th').evaluate('(e)=>e.style.backgroundColor')=='rgb(255, 223, 0)'
                    assert '36.83' in panel.inner_text()
                    if case=='partial':assert panel.locator('tbody tr').first.locator('td').first.inner_text()=='—'
                else:
                    assert panel.locator('table').count()==0
                    assert '36.83' not in panel.inner_text()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errors,errors
                page.close()
                print('PASS',width,case,flush=True)
        browser.close()
    print('39 browser cases passed')
if __name__=='__main__':main()
