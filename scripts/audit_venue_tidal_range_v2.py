"""Read published tidal-range and water-quality labels; do not infer station suitability."""
import json,re,time
from html.parser import HTMLParser
from urllib.request import urlopen
from pathlib import Path
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,d):
        if d.strip():self.parts.append(d.strip())
def main():
    rows=[]
    for venue in range(1,25):
        url=f'https://www.boatrace.jp/owpc/pc/data/stadium?jcd={venue:02d}'
        row=dict(venue=venue,source_url=url,water_quality=None,published_tidal_range=None)
        try:
            with urlopen(url,timeout=20) as r:html=r.read().decode('utf-8')
            p=Text();p.feed(html);s=' '.join(p.parts)
            for field,pattern in [('water_quality',r'水質\s*[：:]?\s*(淡水|海水|汽水)'),('published_tidal_range',r'干満差\s*[：:]?\s*(あり|なし|有り|無し|有|無)')]:
                found=set(re.findall(pattern,s))
                if len(found)==1:row[field]=found.pop()
        except Exception as e:row['error']=type(e).__name__
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True);time.sleep(1)
    Path('venue-tidal-range-review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    assert all(r['water_quality'] and r['published_tidal_range'] for r in rows)
if __name__=='__main__':main()
