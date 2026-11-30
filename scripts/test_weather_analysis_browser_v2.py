from pathlib import Path
from playwright.sync_api import sync_playwright
from copy import deepcopy

def main():
    script=Path('v2-weather-analysis.js').read_text(encoding='utf-8')
    html='<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><section id="v2-weather-analysis"></section><script>'+script+'</script></html>'
    base=dict(schema_version=1,normal_total=20,groups=[dict(dimension='wind_speed',label='3–5',starts=8,wins=2,finish_sum=26),dict(dimension='reference_tide',label='rising',starts=10,wins=2,finish_sum=32)])
    cases=('valid','empty','duplicate','bad_counts','bad_finish','unknown_label','missing','over_total')
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (375,768,1280):
            for case in cases:
                d=deepcopy(base)
                if case=='empty':d['groups']=[]
                if case=='duplicate':d['groups'].append(deepcopy(d['groups'][0]))
                if case=='bad_counts':d['groups'][0]['wins']=9
                if case=='bad_finish':d['groups'][0]['finish_sum']=2
                if case=='unknown_label':d['groups'][0]['label']='invalid'
                if case=='over_total':d['groups'].append(dict(dimension='wind_speed',label='6+',starts=13,wins=0,finish_sum=39))
                page=browser.new_page(viewport={'width':width,'height':900})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.route('https://preview.invalid/',lambda r:r.fulfill(content_type='text/html',body=html))
                page.route('**/data/weather-condition-analysis-v2.json',lambda r:r.fulfill(status=404,body='missing') if case=='missing' else r.fulfill(json=d))
                page.goto('https://preview.invalid/')
                panel=page.locator('#v2-weather-analysis')
                if case=='valid':
                    panel.get_by_text('1着率 25.0%｜平均着順 3.25',exact=True).wait_for()
                    assert panel.get_by_text('少数標本（10走未満）・参考値',exact=True).count()==1
                    assert panel.get_by_text('照合済み 8 / 通常着順 20走',exact=True).count()==1
                    assert panel.get_by_text('分析対象データ未確認',exact=True).count()==1
                elif case=='empty':
                    panel.get_by_text('分析対象データ未確認',exact=True).first.wait_for()
                    assert panel.get_by_text('分析対象データ未確認',exact=True).count()==3
                else:
                    panel.get_by_text('照合済み分析データは未公開、または確認できません。',exact=True).wait_for()
                    assert panel.get_by_text('1着率',exact=False).count()==0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errors,errors
                page.close()
                print('PASS',width,case,flush=True)
        browser.close()
    print('24 browser cases passed')
if __name__=='__main__':main()
