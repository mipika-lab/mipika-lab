"""Discover official race information links without guessing unpublished measurements."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
from pathlib import Path

BASE='https://www.boatrace-amagasaki.jp/'
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.active=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a' and a.get('href'):
            self.active={'href':a['href'],'text':a.get('title','')}
        elif tag=='iframe' and a.get('src'):
            self.links.append({'href':a['src'],'text':'iframe'})
        elif tag=='script' and a.get('src'):
            self.links.append({'href':a['src'],'text':'script'})
    def handle_data(self,data):
        if self.active is not None:self.active['text']+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.active is not None:
            self.links.append(self.active);self.active=None

def discover(html,base):
    p=Links();p.feed(html);out=[]
    for link in p.links:
        url=urljoin(base,link['href']);u=urlsplit(url)
        if u.scheme!='https' or u.hostname not in ('boatrace-amagasaki.jp','www.boatrace-amagasaki.jp'):continue
        if u.username or u.password:continue
        text=' '.join(link['text'].split())
        if re.search(r'直前|展示|出走|iframe|script|before|race',text+' '+u.path,re.I):
            row={'url':url,'label':text}
            if row not in out:out.append(row)
    return out

def main():
    with urlopen(Request(BASE,headers={'User-Agent':'MipikaLabSourceAudit/1.0'}),timeout=25) as r:
        html=r.read().decode('utf-8',errors='replace');base=r.geturl()
    links=discover(html,base)
    Path('amagasaki-source-review.json').write_text(json.dumps({'source':base,'links':links,'measurements_verified':False},ensure_ascii=False,indent=2),encoding='utf-8')
    for link in links:print(link['label'],link['url'])
    assert links,'No official race information candidates'
if __name__=='__main__':main()
