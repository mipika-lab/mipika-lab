"""Capture candidate official measurement table structure without assigning race identities."""
import json,time
from pathlib import Path
from html.parser import HTMLParser
from audit_amagasaki_exhibition_detail_v2 import get
from probe_amagasaki_original_v2 import discover,BASE

class Tables(HTMLParser):
    def __init__(self):
        super().__init__();self.tables=[];self.stack=[];self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='table':
            t=[];self.tables.append(t);self.stack.append(t)
        elif tag=='tr' and self.stack:self.stack[-1].append([])
        elif tag in ('td','th') and self.stack and self.stack[-1]:
            self.cell={'tag':tag,'text':'','attrs':dict(attrs)}
            self.stack[-1][-1].append(self.cell)
        elif tag=='img' and self.cell is not None:
            self.cell['text']+=' '+dict(attrs).get('alt','')
    def handle_data(self,data):
        if self.cell is not None:self.cell['text']+=data
    def handle_endtag(self,tag):
        if tag in ('td','th'):self.cell=None
        elif tag=='table' and self.stack:self.stack.pop();self.cell=None

def main():
    html,base=get(BASE)
    candidates=[r for r in discover(html,base) if r['label'].strip() in ('直前情報','展示情報') and '/modules/news/' not in r['url']]
    report=[]
    Path('amagasaki-home.html').write_text(html,encoding='utf-8')
    # The homepage can use buttons or JavaScript rather than ordinary links.
    import re
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(html,'html.parser')
    controls=[dict(tag=e.name,attrs=e.attrs,html=str(e)[:1600]) for e in soup.find_all(['a','button','li','input','iframe','script']) if (e.get_text(' ',strip=True) in ('直前情報','展示情報') or e.name in ('iframe','script'))]
    Path('amagasaki-navigation-review.json').write_text(json.dumps(controls,ensure_ascii=False,indent=2),encoding='utf-8')
    for i,link in enumerate(candidates[:6]):
        try:
            html,url=get(link['url'])
            p=Tables();p.feed(html)
            Path(f'amagasaki-measurement-{i}.html').write_text(html,encoding='utf-8')
            matches=[]
            for table in p.tables:
                s=' '.join(c['text'] for row in table for c in row)
                if any(k in s for k in ('1周','１周','一周','まわり足')):
                    matches.append(table)
            report.append(dict(url=url,label=link['label'],candidate_tables=matches,related_links=discover(html,url),verified=False))
        except Exception as e:report.append(dict(url=link['url'],error=type(e).__name__))
        time.sleep(1)
    Path('amagasaki-measurement-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in report:print(r['url'],'candidate tables:',len(r.get('candidate_tables',[])))
    assert any(r.get('candidate_tables') for r in report),'No measurement tables found; inspect saved pages and linked resources'
if __name__=='__main__':main()
