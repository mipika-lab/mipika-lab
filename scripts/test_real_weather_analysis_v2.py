import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from build_weather_condition_stats_v2 import summarize
from extract_analysis_targets_v2 import extract

def main():
    root=Path('weather-preview')
    rows=json.loads((root/'official-weather-review.json').read_text())
    data=json.loads((root/'data/weather-condition-analysis-v2.json').read_text())
    targets=extract(Path('index.html').read_text(encoding='utf-8'))
    expected={(r['date'],r['venue'],r['race'],int(r['finish'])) for r in targets['races'] if str(r['finish']) in ('1','2','3','4','5','6')}
    assert len(rows)==len(expected)==175
    assert {(r['date'],r['venue'],r['race'],r['finish']) for r in rows}==expected
    assert all(r['verified'] and r['weather_observation_verified'] for r in rows)
    assert data['groups']==summarize(rows)
    assert sum(g['starts'] for g in data['groups'] if g['dimension']=='wind_speed')==175
    script=Path('v2-weather-analysis.js').read_text(encoding='utf-8')
    html=Path('index.html').read_text(encoding='utf-8')
    assert 'id="v2-weather-analysis"' in html and 'v2-weather-analysis.js' in html
    preview='<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-weather-analysis"></section><script>'+script+'</script></html>'
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (375,768,1280):
            page=browser.new_page(viewport={'width':width,'height':900})
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.route('https://preview.invalid/',lambda r:r.fulfill(content_type='text/html',body=preview))
            page.route('**/data/weather-condition-analysis-v2.json',lambda r:r.fulfill(json=data))
            page.goto('https://preview.invalid/')
            panel=page.locator('#v2-weather-analysis')
            panel.get_by_text('照合済み 175 / 通常着順 175走',exact=True).wait_for()
            assert panel.get_by_text('1着率',exact=False).count()==len(data['groups'])
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not errors,errors
            page.screenshot(path=str(root/f'weather-{width}.png'),full_page=True)
            page.close()
            print('PASS',width,flush=True)
        browser.close()
if __name__=='__main__':main()
