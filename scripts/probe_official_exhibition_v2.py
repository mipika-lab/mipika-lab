"""Inspect official beforeinfo markup for a known historical race without publishing data."""
from urllib.request import Request,urlopen
from html.parser import HTMLParser
import json
from pathlib import Path

URL='https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd=20261117&jcd=13&rno=1'

class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables=[]
        self.stack=[]
    def handle_starttag(self,tag,attrs):
        if tag=='table':
            item={'attrs':dict(attrs),'events':[]}
            self.tables.append(item)
            self.stack.append(item)
        if self.stack:
            self.stack[-1]['events'].append(['start',tag,dict(attrs)])
    def handle_data(self,data):
        if self.stack and data.strip():
            self.stack[-1]['events'].append(['text',data.strip()])
    def handle_endtag(self,tag):
        if self.stack:
            self.stack[-1]['events'].append(['end',tag])
            if tag=='table': self.stack.pop()

def main():
    with urlopen(Request(URL,headers={'User-Agent':'MipikaLabExhibitionAudit/1.0'}),timeout=30) as res:
        html=res.read().decode('utf-8')
    p=Tables();p.feed(html)
    assert p.tables,'No tables'
    out={'source_url':URL,'tables':p.tables}
    Path('official-exhibition-markup-review.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    for i,t in enumerate(p.tables):
        text=' '.join(e[1] for e in t['events'] if e[0]=='text')
        print(i,t['attrs'],text[:300])
    assert '展示' in html and 'スタート展示' in html,'Expected sections missing'
if __name__=='__main__':main()
