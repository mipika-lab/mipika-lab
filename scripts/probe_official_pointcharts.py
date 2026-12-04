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
    # Cover every race in rotating batches, prioritizing the next scheduled race.
    now=datetime.now(JST)
    by_venue={}
    for c in cards:by_venue.setdefault(c["venue"],[]).append(c)
    def select(group):
        def deadline(c):
            try:return datetime.fromisoformat(c["date"]+"T"+c["deadline"]+":00+09:00")
            except (ValueError,KeyError,TypeError):return datetime.min.replace(tzinfo=JST)
        future=[c for c in group if deadline(c)>now]
        primary=min(future,key=deadline) if future else max(group,key=lambda c:c["race"])
        # Rotate over every race number on a 15-minute schedule. Each run
        # requests at most three distinct races per venue.
        slot=(now.hour*60+now.minute)//15
        rotation={slot%6*2+1,slot%6*2+2}
        return [primary]+[c for c in group if c["race"] in rotation and c["race"]!=primary["race"]]
    selected=[c for group in by_venue.values() for c in select(group)]
    # Persist each completed request so a slow venue cannot erase other captures.
    from concurrent.futures import as_completed
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(capture,c,root) for c in selected]
        for future in as_completed(futures):
            row=future.result()
            rows.append(row)
            tmp=root/"report.tmp"
            tmp.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
            tmp.replace(root/"report.json")
            print("POINTCHART",json.dumps(row,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
