import datetime as dt
from pathlib import Path
from playwright.sync_api import sync_playwright
DAY='2026-11-30'
NOW=dt.datetime.fromisoformat(DAY+'T12:00:00+09:00')
def main():
    script=Path('v2-live-view.js').read_text(encoding='utf-8')
    html='<html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-live-view"></section><script>'+script+'</script></html>'
    cases=['valid','calm','old','future','wrong_venue','wrong_date','wrong_race','future_observation','missing','missing_optional','cancelled']
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for case in cases:
            w=dict(date=DAY,venue=13,requested_race=8,observation_race=7,source='boatrace.jp',collected_at=NOW.isoformat(),wind_speed_mps=4,wave_height_cm=3,air_temperature_c=12,water_temperature_c=15)
            r=dict(venue=13,race=8,boat=3,status='scheduled',deadline='12:10',water_weather=w)
            if case=='calm':w['wind_speed_mps']=0
            if case=='old':w['collected_at']=(NOW-dt.timedelta(seconds=121)).isoformat()
            if case=='future':w['collected_at']=(NOW+dt.timedelta(seconds=10)).isoformat()
            if case=='wrong_venue':w['venue']=12
            if case=='wrong_date':w['date']='2026-11-29'
            if case=='wrong_race':w['requested_race']=9
            if case=='future_observation':w['observation_race']=9
            if case=='missing':r.pop('water_weather')
            if case=='missing_optional':w['wave_height_cm']=None
            if case=='cancelled':r['status']='cancelled'
            snap=dict(schema_version=1,racer_id=5264,date=DAY,collected_at=NOW.isoformat(),races=[r])
            page=browser.new_page(viewport={'width':375,'height':900},timezone_id='Asia/Tokyo')
            page.clock.install(time=NOW)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.route('https://preview.invalid/',lambda route:route.fulfill(content_type='text/html',body=html))
            page.route('**/data/live_v2/*.json',lambda route:route.fulfill(json=snap))
            page.goto('https://preview.invalid/')
            page.locator('.v2-live-race').wait_for()
            p=page.locator('.v2-water-weather')
            if case=='cancelled':assert p.count()==0
            elif case in ('valid','calm','missing_optional'):
                text=p.inner_text()
                assert '7R時点' in text and '対象レースとは異なる観測時点' in text
                assert ('0 m/s' if case=='calm' else '4 m/s') in text
                assert ('無風' if case=='calm' else '風向未確認') in text
                assert ('未取得' if case=='missing_optional' else '3 cm') in text
            else:
                assert '気象情報未取得' in p.inner_text()
                assert p.locator('dl').count()==0
            assert not errors,errors
            page.close()
            print('PASS',case)
        browser.close()
if __name__=='__main__':main()
