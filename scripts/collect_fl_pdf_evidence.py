"""Official Fukuoka/Tsu PDF positive-only unserved FL diagnostics."""
import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup

JST=dt.timezone(dt.timedelta(hours=9))
SOURCES={
  22:("https://www.boatrace-fukuoka.com/modules/pdf/","/uploads/syussou_pdf/honjyo/","{key}_22_1.pdf",3),
  9:("https://boatrace-tsu.com/modules/raceinfo/?page=index_pdf","/uploads/cdn/pdf/syussou/","09_{key}_1.pdf",1),
}
def norm(s):return unicodedata.normalize("NFKC",s)
def compact(s):return re.sub(r"\s+","",norm(s))
def pdf_link(html,venue,day):
    index,prefix,pattern,_=SOURCES[venue]
    expected=prefix+pattern.format(key=day.replace("-",""))
    links=set()
    for a in BeautifulSoup(html,"html.parser").select("a[href]"):
        url=urljoin(index,a["href"])
        u=urlsplit(url)
        if u.scheme=="https" and u.netloc==urlsplit(index).netloc and u.path==expected:
            links.add(url)
    if not links:raise FileNotFoundError("dated official PDF not listed")
    # Identical host/path, differing only in cache-busting query parameters.
    return sorted(links)[-1]

def get(url,limit):
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabResearch/1.0"}),timeout=20) as res:
        if res.geturl()!=url:raise ValueError("unexpected redirect")
        raw=res.read(limit+1)
    if len(raw)>limit:raise ValueError("response too large")
    return raw

def positive(reg,days):
    if not re.fullmatch(r"\d{4}",reg) or not 1<=days<=365:
        raise ValueError("invalid evidence")
    return dict(registration=reg,days=days,kind=None,incident_count=None)

def parse_fukuoka(lines):
    lines=[compact(x) for x in lines if compact(x)]
    hits=[i for i,x in enumerate(lines) if x=="F・L未消化選手"]
    if len(hits)!=1:raise ValueError("missing or ambiguous FL heading")
    rows=[];days=None
    for x in lines[hits[0]+1:]:
        m=re.fullmatch(r"[◎○](\d+)日間?",x)
        if m:days=int(m[1]);continue
        m=re.fullmatch(r"(\d{4})([^\d]+)",x)
        if m and days is not None:rows.append(positive(m[1],days));continue
        raise ValueError("unexpected FL box content")
    return rows

def parse_tsu(text):
    text=norm(text)
    if "前検日時点" not in compact(text) or "F・L休み未消化" not in compact(text):
        raise ValueError("pre-inspection basis not verified")
    rows=[]
    for line in text.splitlines():
        # Each physical row contains up to two separate roster entries.
        chunks=re.split(r"(?<!\S)(?=[AB][12]\s+\d{4}(?:\s|$))",line)
        for chunk in chunks:
            m=re.match(r"^\s*[AB][12]\s+(\d{4})\s+",chunk)
            if not m:continue
            # A positive day count must directly follow the roster win rate.
            days=re.findall(r"(?<!\d)\d{1,2}\.\d{2}\s+(\d{1,3})\s*日(?:\s|$)",chunk)
            if len(days)>1:raise ValueError("ambiguous days")
            if days:rows.append(positive(m[1],int(days[0])))
    return rows

def crop_fukuoka(xml):
    # The dedicated box is in the lower left of the verified page-three layout.
    root=ET.fromstring(xml)
    pages=root.findall(".//{*}page")
    if len(pages)!=1:raise ValueError("unexpected page count")
    p=pages[0]; w=float(p.attrib["width"]); h=float(p.attrib["height"])
    if not w>0 or not h>0:raise ValueError("invalid page geometry")
    words=[]
    for node in p.findall(".//{*}word"):
        x=float(node.attrib["xMin"])/w; xr=float(node.attrib["xMax"])/w
        y=float(node.attrib["yMin"])/h
        if .035<=x and xr<=.113 and .894<=y<=.970:
            words.append((y,x,node.text or ""))
    lines=[]
    for y,x,s in sorted(words):
        if not lines or abs(y-lines[-1][0])>.003:
            lines.append((y,[(x,s)]))
        else:lines[-1][1].append((x,s))
    return ["".join(s for _,s in sorted(words)) for _,words in lines]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("date")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    dt.date.fromisoformat(a.date)
    a.output.mkdir(parents=True,exist_ok=True)
    reports=[]
    for venue,(index,_,_,page) in SOURCES.items():
        report=dict(venue=venue,date=a.date,index_url=index,complete=False)
        try:
            url=pdf_link(get(index,2_000_000),venue,a.date)
            raw=get(url,12_000_000)
            if not raw.startswith(b"%PDF-"):raise ValueError("not PDF")
            dest=a.output/f"{venue:02}.pdf";dest.write_bytes(raw)
            report.update(source_url=url,sha256=hashlib.sha256(raw).hexdigest(),observed_at=dt.datetime.now(JST).isoformat())
            mode="-bbox-layout" if venue==22 else "-layout"
            content=subprocess.run(["pdftotext","-f",str(page),"-l",str(page),mode,str(dest),"-"],capture_output=True,check=True,timeout=20).stdout.decode("utf-8")
            (a.output/f"{venue:02}.txt").write_text(content)
            rows=parse_fukuoka(crop_fukuoka(content)) if venue==22 else parse_tsu(content)
            if not rows or len({r["registration"] for r in rows})!=len(rows):raise ValueError("no unique positive evidence")
            report.update(status="collected",rows=rows,basis="dated_card" if venue==22 else "pre_inspection_snapshot")
        except FileNotFoundError as exc:
            report.update(status="not_listed",error=str(exc)[:300])
        except Exception as exc:
            report.update(status="unverified",error=str(exc)[:300])
        reports.append(report)
        print(venue,report["status"],len(report.get("rows",[])),report.get("error",""),flush=True)
    (a.output/"pdf-report.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2)+"\n")
    if any(r["status"]=="unverified" for r in reports):raise SystemExit(1)
if __name__=="__main__":main()
