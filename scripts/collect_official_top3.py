"""Supplement daily archive with official national/local top-three rates."""
import argparse,json,re,unicodedata
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from stage_official_pointcharts import Tables,norm
from collect_start_penalties import parse as parse_fl
JST=timezone(timedelta(hours=9))
def signature(e):
    return (str(e["registration"]),*(e.get(k) for k in ("national_win","national_top2","local_win","local_top2")))
def title_norm(value):
    # Official HTML uses U+301C; the archive uses ASCII/fullwidth tilde.
    return norm(value).replace("〜","~")

def parse(raw,card):
    p=Tables();p.feed(raw.decode("utf-8"))
    if not card.get("meeting_title") or title_norm(card["meeting_title"]) not in title_norm("".join(p.parts)):raise ValueError("meeting title")
    tables=[t for t in p.tables if t and all(x in norm("".join(c[0] for row in t[:3] for c in row)) for x in ("全国","当地","3連率","登録番号"))]
    if len(tables)!=1:raise ValueError("table identity")
    expected={e["lane"]:e for e in card["entries"]};rows={}
    def numbers(cell):
        parts=unicodedata.normalize("NFKC",cell).split()
        if len(parts)!=3:raise ValueError("stat count")
        return [None if x in ("-","--","—") else float(x) for x in parts]
    for row in tables[0]:
        if len(row)<8 or not re.fullmatch(r"[1-6]",norm(row[0][0])):continue
        # Series-history subrows may start with a course number 1–6, too.
        # Only the main racer row contains the registration / grade cell.
        reg=re.match(r"^(\d{4})/(?:A[12]|B[12])",norm(row[2][0]))
        if not reg:continue
        lane=int(norm(row[0][0]));e=expected[lane]
        if reg[1]!=str(e["registration"]) or lane in rows:raise ValueError(f"lane registration: lane {lane}, expected {e['registration']}, got {reg[1]}")
        n,l=numbers(row[4][0]),numbers(row[5][0])
        for vals in (n,l):
            win,top2,top3=vals
            if win is not None and not 0<=win<=10:raise ValueError("invalid win rate")
            if top2 is not None and not 0<=top2<=100:raise ValueError("invalid top2")
            if top3 is not None and (not 0<=top3<=100 or top2 is None or top3<top2):raise ValueError("invalid top3")
        rows[lane]=dict(registration=str(e["registration"]),national_top3=n[2],local_top3=l[2],official_national_win=n[0],official_national_top2=n[1],official_local_win=l[0],official_local_top2=l[1])
    if set(rows)!=set(expected):raise ValueError("six lanes")
    return rows
def fetch(card):
    url="https://www.boatrace.jp/owpc/pc/race/racelist?"+urlencode(dict(hd=card["date"].replace("-",""),jcd=f'{card["venue"]:02}',rno=card["race"]))
    with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0 (MipikaLab research)"}),timeout=12) as res:
        if res.geturl()!=url:raise ValueError("redirect")
        raw=res.read(1500001)
    if len(raw)>1500000:raise ValueError("response size")
    rows=parse(raw,card)
    try:
        entries=parse_fl(raw.decode("utf-8"),card["date"],card["venue"],card["race"],[e["registration"] for e in card["entries"]])
        for row in rows.values():
            counts=entries[row["registration"]]
            row["official_fl_current"]={k:counts[k]["current"] for k in ("F","L")}
            row["official_fl_observed_at"]=datetime.now(JST).isoformat()
    except (ValueError,KeyError,TypeError) as exc:
        print("Shared F/L parse unavailable",card["venue"],card["race"],str(exc),flush=True)
    return rows,url
def valid_existing(card, path):
    """Skip only supplements that still match the current program."""
    try:
        data=json.loads(path.read_text())
        if data.get("schema_version")!=2 or any(data.get(k)!=card.get(k) for k in ("date","venue","race","meeting_title")):
            return False
        rows=data["rows"]
        if len(rows)!=6 or len({r["lane"] for r in rows})!=6:
            return False
        by_lane={r["lane"]:r for r in rows}
        for e in card["entries"]:
            row=by_lane[e["lane"]]
            if signature(row)!=signature(e): return False
            for prefix in ("national","local"):
                v=row.get(prefix+"_top3")
                w=row.get("official_"+prefix+"_win")
                t=row.get("official_"+prefix+"_top2")
                if not (type(w) in (int,float) and 0<=w<=10 and type(t) in (int,float) and type(v) in (int,float) and 0<=t<=v<=100):
                    return False
        return True
    except (OSError,ValueError,KeyError,TypeError):
        return False

def collect(group,out):
    cache={}
    for card in group:
        try:
            if not all(signature(e) in cache for e in card["entries"]):
                rows,url=fetch(card)
                for e in card["entries"]:cache[signature(e)]=(rows[e["lane"]],url)
            rows=[dict(lane=e["lane"],**cache[signature(e)][0],source_url=cache[signature(e)][1],national_win=e["national_win"],national_top2=e["national_top2"],local_win=e["local_win"],local_top2=e["local_top2"]) for e in card["entries"]]
            dest=out/card["date"].replace("-","")/f'{card["venue"]:02}-{card["race"]:02}.json'
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_text(json.dumps(dict(schema_version=2,date=card["date"],venue=card["venue"],race=card["race"],meeting_title=card["meeting_title"],observed_at=datetime.now(JST).isoformat(),rows=rows),ensure_ascii=False)+"\n")
            print("TOP3_READY",dest,flush=True)
        except Exception as exc:print("TOP3_SKIP",card["venue"],card["race"],str(exc)[:150],flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("day");p.add_argument("--programs",type=Path,default=Path("data/programs"));p.add_argument("--output",type=Path,default=Path(".local/top3"));p.add_argument("--existing",type=Path);a=p.parse_args()
    groups={}
    for f in sorted((a.programs/a.day.replace("-","")).glob("??-??.json")):
        c=json.loads(f.read_text())
        if c["date"]==a.day and 1<=c["venue"]<=24:
            if a.existing and valid_existing(c,a.existing/a.day.replace("-","")/f.name):
                continue
            groups.setdefault(c["venue"],[]).append(c)
    print("TOP3_TARGETS",a.day,sum(map(len,groups.values())),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda group:collect(group,a.output),groups.values()))
if __name__=="__main__":main()
