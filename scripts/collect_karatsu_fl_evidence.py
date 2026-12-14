"""Capture explicitly listed Karatsu unserved F/L periods as diagnostic evidence.
Never convert a period into an F or L count or infer zero from omission.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup

URL="https://www.boatrace-karatsu.jp/sp/index.php?page=raceinfo-marutoku"
JST=dt.timezone(dt.timedelta(hours=9))
HEADING="フライング・出遅れ休み未消化選手"
DATE=r"\d{4}/\d{2}/\d{2}"

def norm(s):
    return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))

def date(s):
    return dt.date.fromisoformat(s.replace("/","-"))

def parse(html,observed_at):
    if observed_at.utcoffset() is None:
        raise ValueError("observation timezone required")
    soup=BeautifulSoup(html,"html.parser")
    headings=[h for h in soup.find_all(["h2","h3","h4","h5"]) if norm(h.get_text())==HEADING]
    if len(headings)!=1:
        raise ValueError("unserved section not unique")
    parts=[]
    table=None
    for element in headings[0].next_elements:
        name=getattr(element,"name",None)
        if name in ("h2","h3","h4","h5"):break
        if name=="table":
            table=element
            break
        if isinstance(element,str):parts.append(str(element))
    matches=re.findall(r"集計期間:("+DATE+r")~("+DATE+r")",norm("".join(parts)))
    if len(matches)!=1:
        raise ValueError("scope not verified")
    lo,hi=map(date,matches[0])
    if lo>hi:raise ValueError("invalid scope")
    if table is None:raise ValueError("table unavailable; not evidence of zero")
    trs=table.find_all("tr")
    if not trs:raise ValueError("missing header")
    header=[norm(c.get_text()) for c in trs[0].find_all(["th","td"],recursive=False)]
    if len(header)!=4 or not all(x in header[0] for x in ("登番","級別","選手名")) or header[1:]!=["支部","F・L休み期間","日数"]:
        raise ValueError("unexpected columns")
    rows=[]
    seen=set()
    for tr in trs[1:]:
        cells=[norm(c.get_text()) for c in tr.find_all("td",recursive=False)]
        if not cells:continue
        if len(cells)!=4:raise ValueError("unexpected row")
        reg=re.match(r"^(\d{4})/[AB][12]",cells[0])
        period=re.fullmatch("("+DATE+")~("+DATE+")",cells[2])
        if not reg or not period or not re.fullmatch(r"\d+",cells[3]):raise ValueError("unverified period row")
        start,end=map(date,period.groups())
        days=int(cells[3])
        if start>end or (end-start).days+1!=days or not lo<=start<=hi:
            raise ValueError("inconsistent period")
        key=(reg[1],start,end)
        if key in seen:raise ValueError("duplicate period")
        seen.add(key)
        rows.append(dict(registration=reg[1],start=start.isoformat(),end=end.isoformat(),days=days,kind=None,incident_count=None))
    if not rows:raise ValueError("no positive evidence")
    return dict(source_url=URL,observed_at=observed_at.isoformat(),scope_start=lo.isoformat(),scope_end=hi.isoformat(),
                basis="pre_inspection_snapshot_current_meeting",complete=False,rows=rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    with urlopen(Request(URL,headers={"User-Agent":"MipikaLabResearch/1.0"}),timeout=15) as r:
        if r.geturl()!=URL:raise ValueError("unexpected redirect")
        raw=r.read(2000001)
    if len(raw)>2000000:raise ValueError("large response")
    observed=dt.datetime.now(JST)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"karatsu.html").write_bytes(raw)
    data=parse(raw,observed)
    data["sha256"]=hashlib.sha256(raw).hexdigest()
    (a.output/"karatsu.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print("Karatsu diagnostic period rows:",len(data["rows"]))

if __name__=="__main__":main()
