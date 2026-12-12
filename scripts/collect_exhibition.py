"""Collect a single official pre-race exhibition snapshot after permission review.

Requires beautifulsoup4. No automatic polling or publication is enabled.
"""
import argparse
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse, parse_qs
from bs4 import BeautifulSoup

JST=dt.timezone(dt.timedelta(hours=9))

def verify_race_identity(html, program):
    """Require matching race navigation links in the returned official page."""
    soup=BeautifulSoup(html,"html.parser")
    expected={"hd":dt.date.fromisoformat(program["date"]).strftime("%Y%m%d"),
              "jcd":f'{program["venue"]:02}',"rno":str(program["race"])}
    for endpoint in ("racelist","raceresult"):
        links=soup.select(".tab3 a[href]")
        matches=[parse_qs(urlparse(a["href"]).query) for a in links
                 if urlparse(a["href"]).path=="/owpc/pc/race/"+endpoint]
        if len(matches)!=1 or any(matches[0].get(k)!=[v] for k,v in expected.items()):
            raise ValueError("race identity mismatch: "+endpoint)

def equipment_columns(table):
    # Official beforeinfo has multirow headers. Map the first physical data
    # row, where the weight column occupies one cell despite adjustment weight
    # appearing in the second header row.
    for tr in table.select("thead tr"):
        labels = [re.sub(r"\s+", "", unicodedata.normalize("NFKC", th.get_text("", strip=True)))
                  for th in tr.find_all("th", recursive=False)]
        if labels[:8] == ["枠","写真","ボートレーサー","体重","展示タイム","チルト","プロペラ","部品交換"]:
            return {"propeller":6,"parts":7}
        columns = []
        for th,label in zip(tr.find_all("th", recursive=False),labels):
            try:
                span = int(th.get("colspan", 1))
            except ValueError:
                return {}
            if not 1 <= span <= 20:
                return {}
            columns.extend([label] * span)
        if len(columns) >= 8 and columns[4] == "展示タイム":
            return {key: columns.index(label) for key, label in
                    (("parts", "部品交換"), ("propeller", "プロペラ"))
                    if columns.count(label) == 1}
    return {}

def equipment(cells, columns, published):
    if not published or not columns:
        return dict(parts_replaced=None, new_propeller=None)
    def read(key):
        i = columns.get(key)
        if i is None or i >= len(cells):
            return None
        return unicodedata.normalize("NFKC", cells[i].get_text(" ", strip=True))
    parts = read("parts")
    prop = read("propeller")
    empty = ("", "-", "—", "－", "なし")
    return dict(parts_replaced=None if parts is None else "" if parts in empty else parts,
                new_propeller=None if prop is None else True if re.sub(r"\s+", "", prop) in ("新", "新ペラ", "新品") else False if prop in empty else None)

def parse(html, program, allow_partial=False, equipment_only=False):
    soup=BeautifulSoup(html,"html.parser")
    expected={e["lane"]:e for e in program["entries"]}
    if set(expected)!=set(range(1,7)) or len(program["entries"])!=6:
        raise ValueError("invalid program lanes")
    candidates=[]
    for table in soup.find_all("table"):
        header="".join(t.get_text("",strip=True) for t in table.find_all("th"))
        if "展示タイム" not in header or "ボートレーサー" not in header:
            continue
        columns=equipment_columns(table)
        rows=[]
        for body in table.find_all("tbody",recursive=False):
            for tr in body.find_all("tr",recursive=False):
                cells=tr.find_all("td",recursive=False)
                if len(cells)<6: continue
                lane=cells[0].get_text(strip=True)
                if lane not in "123456" or len(lane)!=1: continue
                lane=int(lane)
                links=cells[2].find_all("a",href=True)
                regs=[parse_qs(urlparse(a["href"]).query).get("toban",[""])[0] for a in links]
                reg=str(expected[lane]["registration"])
                if reg not in regs: raise ValueError("racer mismatch")
                value=cells[4].get_text(strip=True)
                if not re.fullmatch(r"[0-9]+\.[0-9]{2}",value) or float(value)<=0:
                    if not (allow_partial or equipment_only):raise ValueError("exhibition unavailable")
                    value=None
                motor=expected[lane].get("motor_number")
                if type(motor) is not int or motor<=0: raise ValueError("invalid motor")
                rows.append(dict(lane=lane,registration=reg,motor_number=motor,
                    exhibition_time=float(value) if value is not None else None,straight_time=None,lap_time=None,turn_time=None,**equipment(cells,columns,value is not None or equipment_only)))
        if len(rows)==6 and {r["lane"] for r in rows}==set(range(1,7)):
            candidates.append(sorted(rows,key=lambda r:r["lane"]))
    if len(candidates)!=1: raise ValueError("missing or ambiguous exhibition table")
    result=candidates[0]
    if not equipment_only and not any(r["exhibition_time"] is not None for r in result):
        raise ValueError("exhibition unavailable: all six official exhibition times blank at fetch")
    return result

def parse_start_order(html, allow_partial=False):
    """Read only explicit start-exhibition boat rows; never infer dash from ST."""
    soup=BeautifulSoup(html,"html.parser")
    candidates=[]
    for table in soup.find_all("table"):
        header="".join(th.get_text("",strip=True) for th in table.find_all("th"))
        if "ST" not in header or not ("進入" in header or all(k in header for k in ("スタート展示","コース","並び"))):
            continue
        rows=[]
        st_by_lane={}
        for tr in table.select("tbody > tr"):
            # Official start-exhibition layout marker; verify against saved HTML.
            boats=tr.select(".table1_boatImage1Number")
            if len(boats)!=1:
                continue
            number=boats[0].get_text(strip=True)
            if not re.fullmatch("[1-6]",number):
                continue
            lane=int(number)
            rows.append(lane)
            # Only an explicit ST token in the final cell or combined boat cell.
            cells=tr.find_all("td",recursive=False)
            value=cells[-1].get_text(" ",strip=True) if cells else ""
            match=re.fullmatch(r"(?:[1-6]\s+)?([FL]?\.?[0-9]{2})",value)
            if match:
                st=match.group(1)
                if "." not in st: st=st[:-2]+"."+st[-2:]
                st_by_lane[str(lane)]=st
        if len(rows)==6 and set(rows)==set(range(1,7)):
            candidates.append((rows,st_by_lane))
        elif allow_partial and 1<=len(rows)<6 and len(set(rows))==len(rows):
            candidates.append((rows,st_by_lane))
    if len(candidates)!=1:
        return dict(status="unverified",order=None,slow_count=None)
    rows,st_by_lane=candidates[0]
    result=dict(status="order_only" if len(rows)==6 else "partial_order",order=rows,slow_count=None)
    if len(rows)<6: result["missing_lanes"]=sorted(set(range(1,7))-set(rows))
    if st_by_lane: result["st_by_lane"]=st_by_lane
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("program",type=Path)
    p.add_argument("--deadline",required=True,help="Confirmed local deadline HH:MM")
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,default=Path(".local/exhibition"))
    a=p.parse_args()
    if not a.allow_download: p.error("Confirm official data usage conditions before enabling download")
    d=json.loads(a.program.read_text(encoding="utf-8"))
    day=dt.date.fromisoformat(d["date"])
    v,r=d["venue"],d["race"]
    if d.get("schema_version")!=1 or type(v) is not int or not 1<=v<=24 or type(r) is not int or not 1<=r<=12: raise ValueError("invalid race")
    deadline=dt.datetime.combine(day,dt.time.fromisoformat(a.deadline),JST)
    now=dt.datetime.now(JST)
    if now.date()!=day or now>=deadline: raise ValueError("only current pre-deadline snapshots allowed")
    url="https://www.boatrace.jp/owpc/pc/race/beforeinfo?"+urlencode(dict(hd=day.strftime("%Y%m%d"),jcd=f"{v:02}",rno=r))
    with urlopen(Request(url,headers={"User-Agent":"mipika-lab exhibition research"}),timeout=20) as response:
        actual,target=urlparse(response.geturl()),urlparse(url)
        if (actual.scheme,actual.netloc,actual.path,parse_qs(actual.query))!=(target.scheme,target.netloc,target.path,parse_qs(target.query)): raise ValueError("unexpected redirect")
        html=response.read(2000001)
        if len(html)>2000000: raise ValueError("response too large")
    now=dt.datetime.now(JST)
    if now>=deadline: raise ValueError("deadline passed")
    verify_race_identity(html,d)
    # Persist equipment separately even while all exhibition times are unavailable.
    equipment_rows=parse(html,d,equipment_only=True)
    equipment_dest=a.output.parent/"exhibition-equipment"/day.strftime("%Y%m%d")/f"{v:02}-{r:02}.json"
    equipment_dest.parent.mkdir(parents=True,exist_ok=True)
    equipment_data=dict(schema_version=1,date=d["date"],venue=v,race=r,source="official_pre_race",source_url=url,observed_at=now.isoformat(),entries=[{k:e[k] for k in ("lane","registration","motor_number","parts_replaced","new_propeller")} for e in equipment_rows])
    if any(e["parts_replaced"] is not None or e["new_propeller"] is not None for e in equipment_data["entries"]):
        tmp=equipment_dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(equipment_data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        tmp.replace(equipment_dest)
    entries=parse(html,d)
    original=None
    if v in (12,13,18):
        try:
            from collect_original_exhibition_preview_v2 import collect
            candidate=collect(d["date"],r,v)
            stamp=dt.datetime.fromisoformat(candidate["collected_at"])
            if (candidate["date"],candidate["venue"],candidate["race"])==(d["date"],v,r) and now.date()==stamp.astimezone(JST).date() and now<=stamp<deadline and stamp<=dt.datetime.now(JST):
                original=candidate
        except Exception as exc:
            print("Original exhibition unavailable:",type(exc).__name__)
    out=dict(schema_version=1,date=d["date"],venue=v,race=r,source="official_pre_race",source_url=url,observed_at=now.isoformat(),entries=entries,entry=parse_start_order(html))
    if original is not None:
        out["original_exhibition_candidate"]=original
    dest=a.output/day.strftime("%Y%m%d")/f"{v:02}-{r:02}.json"
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(dest)
    print(dest)

if __name__=="__main__":
    main()
