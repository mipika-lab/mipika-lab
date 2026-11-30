"""Inspect a bounded set of official venue links for original exhibition labels."""
import json,time
from pathlib import Path
from urllib.request import Request,urlopen
from html.parser import HTMLParser
from urllib.parse import urlsplit
from probe_amagasaki_original_v2 import discover,BASE
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,d):
        if d.strip():self.parts.append(d.strip())
def get(url):
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabSourceAudit/1.0'}),timeout=20) as r:
        final=r.geturl()
        if urlsplit(final).hostname not in ('boatrace-amagasaki.jp','www.boatrace-amagasaki.jp'):raise ValueError('External redirect')
        return r.read().decode('utf-8',errors='replace'),final
def main():
    html,base=get(BASE)
    links=discover(html,base)
    candidates=[r for r in links if any(k in r['label'] for k in ('直前','展示'))]
    report=[]
    for link in candidates[:6]:
        try:
            html,url=get(link['url'])
            p=Text();p.feed(html);text=' '.join(p.parts)
            report.append(dict(url=url,label=link['label'],lap_label=any(k in text for k in ('1周','１周','一周')),turn_label='まわり足' in text,related_links=discover(html,url),measurements_verified=False))
        except Exception as e:report.append(dict(url=link['url'],error=type(e).__name__))
        time.sleep(1)
    Path('amagasaki-detail-review.json').write_text(json.dumps(dict(candidates=candidates,results=report),ensure_ascii=False,indent=2),encoding='utf-8')
    for r in report:print(json.dumps({k:v for k,v in r.items() if k!='related_links'},ensure_ascii=False))
    assert report and any(r.get('lap_label') and r.get('turn_label') for r in report),'Original measurement labels not verified; inspect candidates'
if __name__=='__main__':main()
