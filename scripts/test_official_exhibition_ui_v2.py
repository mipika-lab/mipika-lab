"""Browser regression of official exhibition preference using synthetic data."""
import datetime as dt
from copy import deepcopy
from pathlib import Path
from playwright.sync_api import sync_playwright

DAY='2026-11-30'
NOW=dt.datetime.fromisoformat(DAY+'T12:00:00+09:00')
def fixture():
    base=dict(date=DAY,venue=13,race=8,status='complete',rows=[dict(boat=i,course=i,exhibition_time=6.80,start_timing=.12,tilt=-.5) for i in range(1,7)])
    official=deepcopy(base)
    official.update(source='boatrace.jp',collected_at=NOW.isoformat())
    official['rows'][2]['exhibition_time']=6.73
    official['rows'][2]['start_timing']=-.02
    return dict(schema_version=1,racer_id=5264,date=DAY,collected_at=NOW.isoformat(),races=[dict(venue=13,race=8,boat=3,status='scheduled',deadline='12:10',exhibition=base,official_exhibition=official,official_exhibition_status='observed',official_exhibition_differences=[{},{}])])

def main():
    script=Path('v2-live-view.js').read_text(encoding='utf-8')
    html='<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><main><section id="v2-live-view"></section></main><script>'+script+'</script></body></html>'
    cases=['fresh','boundary','expired','future','invalid_stamp','wrong_date','wrong_venue','wrong_race','wrong_source','duplicate_boat','duplicate_course','missing_number','partial','unavailable','official_only','neither','cancelled','live_expiry']
    checked=0
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for case in cases:
            snap=fixture();r=snap['races'][0];o=r['official_exhibition']
            if case in ('boundary','expired','future'):
                age={'boundary':120,'expired':121,'future':-1}[case]
                o['collected_at']=(NOW-dt.timedelta(seconds=age)).isoformat()
            if case=='invalid_stamp':o['collected_at']='bad'
            if case=='wrong_date':o['date']='2026-11-29'
            if case=='wrong_venue':o['venue']=12
            if case=='wrong_race':o['race']=9
            if case=='wrong_source':o['source']='unknown'
            if case=='duplicate_boat':o['rows'][1]['boat']=1
            if case=='duplicate_course':o['rows'][1]['course']=1
            if case=='missing_number':o['rows'][0]['start_timing']=None
            if case=='partial':o['status']='partial';o['rows'].pop()
            if case in ('unavailable','neither'):r['official_exhibition_status']='unavailable'
            if case in ('official_only','neither'):r.pop('exhibition')
            if case=='cancelled':r['status']='cancelled'
            if case=='live_expiry':o['collected_at']=(NOW-dt.timedelta(seconds=119)).isoformat()
            page=browser.new_page(viewport={'width':375,'height':900},timezone_id='Asia/Tokyo')
            page.clock.install(time=NOW)
            page.clock.pause_at(NOW+dt.timedelta(milliseconds=1))
            # Exact 120-second boundary measured relative to frozen clock.
            if case=='boundary':o['collected_at']=(NOW+dt.timedelta(milliseconds=1)-dt.timedelta(seconds=120)).isoformat(timespec='milliseconds')
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.route('https://preview.invalid/',lambda route:route.fulfill(content_type='text/html',body=html))
            page.route('**/data/live_v2/*.json',lambda route:route.fulfill(json=snap))
            page.goto('https://preview.invalid/')
            page.locator('.v2-live-race').wait_for()
            panel=page.locator('.v2-exhibition-links')
            if case=='cancelled':
                assert panel.count()==0
            else:
                text=panel.inner_text()
                table=panel.locator('table')
                if case=='neither':
                    assert table.count()==0 and '展示データ未取得' in text
                elif case in ('fresh','boundary','official_only','live_expiry'):
                    assert '出典：BOAT RACE公式' in text and '補助データとの差異あり（2項目）' in text
                    assert table.locator('tbody tr').nth(2).locator('td').all_text_contents()[:2]==['6.73','F.02']
                    if case=='live_expiry':
                        page.clock.run_for(2000)
                        assert '出典：BoatraceOpenAPI（非公式）' in panel.inner_text()
                        assert table.locator('tbody tr').nth(2).locator('td').all_text_contents()[:2]==['6.80','.12']
                else:
                    assert '出典：BoatraceOpenAPI（非公式）' in text
                    assert '最新値とは限りません' in text
                    assert table.locator('tbody tr').nth(2).locator('td').all_text_contents()[:2]==['6.80','.12']
            assert not errors,errors
            print('PASS',case,flush=True)
            page.close();checked+=1
        browser.close()
    assert checked==len(cases)
    print(f'Browser cases passed: {checked}/{len(cases)}')

if __name__=='__main__':main()
