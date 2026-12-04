"""Capture official race pointcharts independently of venue standings."""
import argparse,json,hashlib
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse
from html.parser import HTMLParser
JST=timezone(timedelta(hours=9))
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,data):self.parts.append(data.strip())
def capture(card,root):
    v,r=card["venue"],card["race"]
    url="https://www.boatrace.jp/owpc/pc/race/pointchart?"+urlencode(dict(hd=card["date"].replace("-",""),jcd=f"{v:02}",rno=r))
    out=dict(venue=v,race=r,date=card["date"],url=url,observed_at=datetime.now(JST).isoformat())
    try:
        with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0 (MipikaLab research)"}),timeout=12) as res:
            if urlparse(res.geturl()).hostname!="www.boatrace.jp":raise ValueError("unexpected host")
            raw=res.read(1500001)
            if len(raw)>1500000:raise ValueError("large response")
        p=Text();p.feed(raw.decode("utf-8"));plain=" ".join(p.parts)
        (root/f"{v:02}-{r:02}.html").write_bytes(raw)
        plain="".join(plain.split())
        out["markers"]={x:x in plain for x in ("得点率早見","必要得点","順位","得点表","得点率")}
        if not all(x in plain for x in ("得点率","必要得点","順位")):
            out["status"]="not_available"
        else:
            (root/f"{v:02}-{r:02}.html").write_bytes(raw)
            out.update(status="candidate",sha256=hashlib.sha256(raw).hexdigest())
    except Exception as exc:out.update(status="error",error=str(exc)[:150])
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("date");p.add_argument("--programs",type=Path,default=Path("data/programs"));p.add_argument("--output",type=Path,default=Path(".local/pointcharts"));a=p.parse_args()
    key=a.date.replace("-","");root=a.output/key;root.mkdir(parents=True,exist_ok=True)
    cards=[]
    for f in sorted((a.programs/key).glob("??-??.json")):
        d=json.loads(f.read_text())
        if d.get("date")==a.date and 1<=d["venue"]<=24 and 1<=d["race"]<=12:cards.append(d)
    # Sample the next scheduled race in every active venue rather than a fixed first race.
    now=datetime.now(JST)
    by_venue={}
    for c in cards:by_venue.setdefault(c["venue"],[]).append(c)
    def select(group):
        def deadline(c):
            try:return datetime.fromisoformat(c["date"]+"T"+c["deadline"]+":00+09:00")
            except (ValueError,KeyError,TypeError):return datetime.min.replace(tzinfo=JST)
        future=[c for c in group if deadline(c)>now]
        return min(future,key=deadline) if future else max(group,key=lambda c:c["race"])
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(lambda c:capture(c,root),[select(g) for g in by_venue.values()]))
    (root/"report.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    for row in rows:print("POINTCHART",json.dumps(row,ensure_ascii=False))
if __name__=="__main__":main()
