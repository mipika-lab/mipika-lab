import datetime as dt
from pathlib import Path
from playwright.sync_api import sync_playwright
DAY='2026-11-30'
NOW=dt.datetime.fromisoformat(DAY+'T12:00:00+09:00')
def main():
    script=Path('v2-live-view.js').read_text(encoding='utf-8')
    html='<html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-live-view"></section><script>'+script+'</script></html>'
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (375,1280):
            for case in ('valid','wrong_venue','wrong_day','missing_point','not_reference','wrong_time','cancelled'):
                t=dict(date=DAY,venue=17,reference_only=True,source='JMA',kind='prediction',station_name='広島',datum='fixture',at=DAY+'T12:30:00+09:00',reference_height_cm=125,trend='rising',samples=[dict(at=f'{DAY}T{i:02d}:00:00+09:00',height_cm=10*i) for i in range(24)],extrema=[dict(kind='high',at=DAY+'T14:00:00+09:00',height_cm=200)])
                r=dict(venue=17,race=8,boat=3,status='scheduled',deadline='12:30',tide_context=t)
                if case=='wrong_venue':t['venue']=13
                if case=='wrong_day':t['date']='2026-11-29'
                if case=='missing_point':t['samples'].pop()
                if case=='not_reference':t['reference_only']=False
                if case=='wrong_time':t['at']=DAY+'T13:30:00+09:00'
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
                panel=page.locator('.v2-tide-context')
                if case in ('valid','wrong_time'):
                    assert panel.locator('svg polyline').count()==1
                    assert len(panel.locator('polyline').get_attribute('points').split())==24
                    text=panel.inner_text()
                    assert '競走水面の実測値ではありません' in text and '満潮 14:00' in text
                    assert ('上げ潮' in text)==(case=='valid')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                else:assert panel.count()==0
                assert not errors,errors
                page.close()
                print('PASS',width,case)
        browser.close()
if __name__=='__main__':main()
