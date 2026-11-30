"""Inventory official stylesheet rules and image references; do not assign bearings."""
import json,re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from urllib.request import urlopen

URL='https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd=20260106&jcd=13&rno=3'
class Links(HTMLParser):
    def __init__(self):super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='link' and 'stylesheet' in a.get('rel','').split() and a.get('href'):
            u=urljoin(URL,a['href'])
            if urlsplit(u).scheme=='https' and urlsplit(u).hostname=='www.boatrace.jp':self.urls.append(u)
def main():
    with urlopen(URL,timeout=25) as r:html=r.read().decode('utf-8')
    p=Links();p.feed(html)
    rules=[]
    for u in list(dict.fromkeys(p.urls))[:12]:
        with urlopen(u,timeout=25) as r:css=r.read().decode('utf-8',errors='replace')
        for selector,body in re.findall(r'([^{}]+)\{([^{}]*)\}',css):
            if re.search(r'is-(wind|direction)\d+',selector):
                rules.append(dict(source=u,selector=selector.strip(),declarations=body.strip()))
    Path('wind-icon-review.json').write_text(json.dumps(dict(rules=rules,verified_mapping=False),ensure_ascii=False,indent=2),encoding='utf-8')
    print('Candidate CSS rules:',len(rules))
    assert rules,'Wind icon stylesheet rules not found'
if __name__=='__main__':main()
