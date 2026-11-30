"""Render official wind sprites in an isolated browser; no inferred bearings."""
import json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
from audit_wind_icon_assets_v2 import URL
def main():
    out=Path('wind-visual-preview');out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={'width':1000,'height':900})
        response=page.goto(URL,wait_until='domcontentloaded',timeout=60000)
        if not response or not response.ok:raise ValueError('Official page unavailable')
        page.locator('.weather1').first.wait_for(state='attached')
        report=page.evaluate("""() => {
          const codes=new Set(), inaccessible=[];
          function scan(rules){for(const rule of rules){
            for(const m of (rule.selectorText||'').matchAll(/is-(?:wind|direction)\\d+/g))codes.add(m[0]);
            if(rule.cssRules)scan(rule.cssRules);
          }}
          for(const sheet of document.styleSheets){try{scan(sheet.cssRules)}catch(e){inaccessible.push(sheet.href)}}
          const src=document.querySelector('.weather1_bodyUnitImage');
          if(!src)throw Error('Official icon missing');
          const panel=document.createElement('div');
          panel.style.cssText='position:absolute;top:0;left:0;z-index:999999;background:white;color:black;width:960px;padding:16px;display:grid;grid-template-columns:repeat(5,1fr);gap:10px';
          const rows=[];
          for(const code of [...codes].sort()){
            const cell=document.createElement('div');cell.style.cssText='min-height:90px;border:1px solid #aaa;padding:8px';
            const label=document.createElement('div');label.textContent=code;cell.append(label);
            const icon=src.cloneNode(true);icon.className=icon.className.replace(/is-(?:wind|direction)\\d+/g,'').trim()+' '+code;cell.append(icon);panel.append(cell);
            document.body.append(panel);
            const style=getComputedStyle(icon);
            rows.push({code,backgroundImage:style.backgroundImage,backgroundPosition:style.backgroundPosition,transform:style.transform,width:style.width,height:style.height});
          }
          return {rows,inaccessible,verified_mapping:false};
        }""")
        assert report['rows'],'No official wind CSS codes'
        page.screenshot(path=str(out/'official-wind-sprites.png'),full_page=True)
        (out/'wind-visual-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Visual candidates:',len(report['rows']))
        browser.close()
if __name__=='__main__':main()
