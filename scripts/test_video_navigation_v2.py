"""Browser regression for official video navigation; no external playback claims."""
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright
DAY='2026-11-30'
NOW=datetime.fromisoformat(DAY+'T12:00:00+09:00')
def main():
    js=Path('v2-live-view.js').read_text(encoding='utf-8')
    html='<html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-live-view"></section><script>'+js+'</script></html>'
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in (375,768,1280):
            for venue in (1,13,24):
                for status in ('scheduled','finished','cancelled'):
                    page=browser.new_page(viewport=dict(width=width,height=900),timezone_id='Asia/Tokyo')
                    page.clock.install(time=NOW)
                    race=dict(venue=venue,race=8,boat=3,status=status,deadline='12:30')
                    snap=dict(schema_version=1,racer_id=5264,date=DAY,collected_at=NOW.isoformat(),races=[race])
                    errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.route('https://preview.invalid/',lambda route:route.fulfill(content_type='text/html',body=html))
                    page.route('**/data/live_v2/*.json',lambda route:route.fulfill(json=snap))
                    page.goto('https://preview.invalid/')
                    page.locator('.v2-live-race').wait_for()
                    nav=page.locator('.v2-video-navigation')
                    if status=='cancelled':
                        assert nav.count()==0
                        assert page.locator('a[href*="boatcast.jp"]').count()==0
                    else:
                        assert nav.locator('a').count()==1
                        jo=f'{venue:02d}'
                        assert page.locator('.v2-exhibition-links a[href*="race.boatcast.jp"]').get_attribute('href')==f'https://race.boatcast.jp/replay?jo={jo}&md=T&race=8&ymd=20261130'
                        expected=f'https://race.boatcast.jp/replay?jo={jo}&race=8&ymd=20261130' if status=='finished' else f'https://race.boatcast.jp/?jo={jo}'
                        assert page.locator('.v2-main-race-links > a').get_attribute('href')==expected
                        link=nav.locator('a')
                        assert link.get_attribute('href')=='https://boatcast.jp/'
                        assert link.get_attribute('target')=='_blank'
                        assert {'noopener','noreferrer'}<=set(link.get_attribute('rel').split())
                        assert DAY in nav.inner_text()
                        assert '8R' in nav.inner_text()
                        assert ('本番リプレイ' in nav.inner_text()) == (status=='finished')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert not errors,errors
                    page.close()
                    print('PASS',width,venue,status,flush=True)
        browser.close()
    print('27 navigation cases passed; external playback not tested')
if __name__=='__main__':main()
