"""Extract historical race identifiers from existing research log, without network access."""
from html.parser import HTMLParser
import re
import json
from pathlib import Path

VENUES="桐生 戸田 江戸川 平和島 多摩川 浜名湖 蒲郡 常滑 津 三国 びわこ 住之江 尼崎 鳴門 丸亀 児島 宮島 徳山 下関 若松 芦屋 福岡 唐津 大村".split()

class LogParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.unresolved=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag!='article' or 'entry' not in a.get('class','').split():
            return
        if a.get('data-finish') in ('中止','欠場'):
            return
        match=re.search(r'(\d{4}-\d{2}-\d{2})\s+.*?\s+(\d{1,2})R',a.get('data-search',''))
        place=a.get('data-place')
        course=a.get('data-course','')
        if not match or place not in VENUES or course not in '123456' or len(course)!=1 or not 1<=int(match[2])<=12:
            self.unresolved.append(a)
            return
        self.rows.append(dict(date=match[1],venue=VENUES.index(place)+1,race=int(match[2]),course=int(course),finish=a.get('data-finish'),winner_course=None,winning_method=None,meeting_type=None))

def extract(html):
    p=LogParser()
    p.feed(html)
    keys=[(r['date'],r['venue'],r['race']) for r in p.rows]
    if len(keys)!=len(set(keys)):
        raise ValueError('Duplicate race identifiers')
    return dict(races=p.rows,unresolved=p.unresolved)

if __name__=='__main__':
    result=extract(Path('index.html').read_text(encoding='utf-8'))
    print(json.dumps(result,ensure_ascii=False,indent=2))
