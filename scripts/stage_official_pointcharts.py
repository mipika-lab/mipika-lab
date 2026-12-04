"""Parse official pointchart tables against the exact saved program. No inferred border."""
import argparse,json,re,hashlib,unicodedata
from pathlib import Path
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlparse,parse_qs
class Tables(HTMLParser):
    def __init__(self):
        super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=="table":self.table=[];self.tables.append(self.table)
        elif tag=="tr" and self.table is not None:self.row=[];self.table.append(self.row)
        elif tag in ("td","th") and self.row is not None:self.cell=["",dict(attrs).get("class","")];self.row.append(self.cell)
    def handle_endtag(self,tag):
        if tag in ("td","th"):self.cell=None
        elif tag=="tr":self.row=None
        elif tag=="table":self.table=None
    def handle_data(self,data):
        self.parts.append(data)
        if self.cell is not None:self.cell[0]+=data+" "
def norm(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))
def parse(raw,meta,card):
    if hashlib.sha256(raw).hexdigest()!=meta["sha256"]:raise ValueError("capture hash")
    url=urlparse(meta["url"]);q=parse_qs(url.query)
    v,r,day=card["venue"],card["race"],card["date"]
    if url.scheme!="https" or url.hostname!="www.boatrace.jp" or url.path!="/owpc/pc/race/pointchart" or q.get("hd")!=[day.replace("-","")] or q.get("jcd")!=[f"{v:02}"] or q.get("rno")!=[str(r)]:raise ValueError("source identity")
    p=Tables();p.feed(raw.decode("utf-8"));page=norm("".join(p.parts))
    if not card.get("meeting_title") or norm(card["meeting_title"]) not in page:raise ValueError("meeting title")
    candidates=[t for t in p.tables if t and all(x in norm("".join(c[0] for c in t[0])) for x in ("枠","得点率","順位","必要得点"))]
    if len(candidates)!=1:raise ValueError("chart table")
    expected={e["lane"]:int(e["registration"]) for e in card["entries"]};rows=[]
    for row in candidates[0][2:]:
        if len(row)!=13:raise ValueError("column count")
        vals=[norm(c[0]) for c in row]
        lane=int(vals[0]);reg=int(re.match(r"(\d{4})/",vals[2]).group(1))
        if expected.get(lane)!=reg:raise ValueError("lane identity")
        def number(s):
            if s in ("","-","--","—","賞典除外","賞除"):return None
            if not re.fullmatch(r"-?\d+(?:\.\d+)?",s):raise ValueError("numeric cell")
            return float(s)
        rate=number(vals[3]);rank=number(vals[4]);need=number(vals[11])
        if rank is not None and (rank!=int(rank) or not 1<=rank<=100):raise ValueError("rank")
        if need is not None and need!=int(need):raise ValueError("need")
        rows.append(dict(lane=lane,registration=reg,rate=rate,rank=rank,need=need,finish_rates=[number(x) for x in vals[5:11]],second_race=vals[12] or None))
    if sorted(x["lane"] for x in rows)!=list(range(1,7)):raise ValueError("six lanes")
    stamp=re.findall(r"(?<!\d)(\d{1,2})R終了時点"," ".join(norm(x) for x in p.parts if x.strip()))
    if len(set(stamp))!=1 or not 0<=int(stamp[0])<=12:raise ValueError("result reference")
    scores=re.search(rf"{r}R得点表"+"".join(rf"{i}着:(\d+)点" for i in range(1,7)),page)
    if not scores:raise ValueError("score table")
    return dict(schema_version=1,source="official_pointchart",date=day,venue=v,race=r,meeting_title=card["meeting_title"],observed_at=meta["observed_at"],source_url=meta["url"],through_race=int(stamp[0]),score_table=list(map(int,scores.groups())),rows=rows)
def main():
    a=argparse.ArgumentParser();a.add_argument("day");a.add_argument("--captures",type=Path,default=Path(".local/pointcharts"));a.add_argument("--programs",type=Path,default=Path("data/programs"));a.add_argument("--output",type=Path,default=Path(".local/pointcharts-staged"));args=a.parse_args()
    key=args.day.replace("-","");root=args.captures/key
    for m in json.loads((root/"report.json").read_text()):
        if m["status"]!="candidate":continue
        name=f'{m["venue"]:02}-{m["race"]:02}'
        try:
            card=json.loads((args.programs/key/(name+".json")).read_text())
            if card["date"]!=args.day or m["date"]!=args.day:raise ValueError("date")
            feed=parse((root/(name+".html")).read_bytes(),m,card)
            dest=args.output/key/(name+".json");dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n")
            print("POINTCHART_READY",name)
        except Exception as e:print("POINTCHART_SKIP",name,str(e))
if __name__=="__main__":main()
