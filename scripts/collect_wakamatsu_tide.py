"""Extract today's tide from the first page only of Wakamatsu's official PDF."""
import re
import unicodedata
import hashlib
import subprocess
from datetime import date
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
from html.parser import HTMLParser

INDEX="https://www.wmb.jp/sp/index.php?page=raceinfo-pdf"

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href: self.links.append(href)

def pdf_link(html,day):
    p=Links(); p.feed(html)
    name="20_"+day.replace("-","")+"_1.pdf"
    urls=set()
    for href in p.links:
        u=urljoin(INDEX,href); s=urlsplit(u)
        if s.scheme=="https" and s.hostname in ("www.wmb.jp","wmb.jp") and s.path.rsplit("/",1)[-1]==name:
            urls.add(u)
    return next(iter(urls)) if len(urls)==1 else None

def parse_cover(text,day):
    text=unicodedata.normalize('NFKC',text)
    d=date.fromisoformat(day)
    if not re.search(r"(?<!\d)"+str(d.month)+r"\s*月\s*"+str(d.day)+r"\s*日",text): return None
    year=str(d.year-2018)
    if not re.search(r"(?:令\s*和\s*"+year+r"(?!\d)\s*年|(?m:^\s*"+year+r"\s*\n\s*令\s*和\s*\n\s*年))",text): return None
    if not re.search(r"若松\s*コード\s*20",text): return None
    types=re.findall(r"大\s*潮|中\s*潮|小\s*潮|長\s*潮|若\s*潮",text)
    if len(types)!=1:return None
    times={}
    paired_text=re.sub(r"(?m)^\s*満\s*潮[ \t]*\n\s*干\s*潮[ \t]*\n\s*\d{1,2}\s*時\s*\d{2}\s*分[ \t]*\n\s*\d{1,2}\s*時\s*\d{2}\s*分","",text)
    for label,kind in (("満潮","high"),("干潮","low")):
        matches=re.findall(r"\s*".join(label)+r"\s*(\d{1,2})\s*時\s*(\d{2})\s*分",paired_text)
        if len(matches)>1:return None
        if matches:times[kind]=matches[0]
    # Poppler plain text may emit the two labels first, then both times.
    pair=re.findall(r"(?m)^\s*満\s*潮[ \t]*\n\s*干\s*潮[ \t]*\n\s*(\d{1,2})\s*時\s*(\d{2})\s*分[ \t]*\n\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text)
    if len(pair)>1:return None
    if pair:
        for kind,value in zip(("high","low"),(pair[0][:2],pair[0][2:])):
            if kind in times and times[kind]!=value:return None
            times[kind]=value
    if set(times)!={"high","low"}:return None
    extrema=[]
    for kind in ("high","low"):
        h,m=map(int,times[kind])
        if h>23 or m>59:return None
        extrema.append(dict(kind=kind,at=f"{day}T{h:02d}:{m:02d}:00+09:00",height_cm=None))
    if extrema[0]["at"]==extrema[1]["at"]:return None
    return dict(date=day,venue=20,tide_type=re.sub(r"\s+","",types[0]),extrema=extrema)

def parse_bbox(xml,day):
    from xml.etree import ElementTree as ET
    root=ET.fromstring(xml)
    pages=root.findall(".//{*}page")
    if len(pages)!=1:return None
    page=pages[0]
    w,h=float(page.attrib["width"]),float(page.attrib["height"])
    if not w or not h:return None
    words=[]
    for node in page.findall(".//{*}word"):
        words.append((float(node.attrib["xMin"])/w,float(node.attrib["yMin"])/h,
                      float(node.attrib["yMax"])/h,node.text or ""))
    # The verified cover places the date/era at left, venue/tide at right.
    # Keep those regions separate to prevent the adjacent calendar from
    # being mistaken for a tide time or the current issue date.
    def region(x0,x1,y0,y1):
        rows=[]
        for x,y,bottom,t in sorted(words,key=lambda a:(a[1],a[0])):
            if not (x0<=x<x1 and y0<=y<y1):continue
            mid=(y+bottom)/2
            match=next((row for row in rows if abs(row[0]-mid)<.004),None)
            if match is None:
                match=[mid,[]];rows.append(match)
            match[1].append((x,t))
        return "\n".join(" ".join(t for x,t in sorted(row)) for _,row in sorted(rows))
    left=region(0,.35,.12,.27)
    right=region(.76,1,.12,.27)
    return parse_cover(left+"\n"+right,day)

def read_url(url,limit):
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabTide/1.0"}),timeout=20) as r:
        if r.geturl()!=url:raise ValueError("redirect")
        raw=r.read(limit+1)
    if len(raw)>limit:raise ValueError("large response")
    return raw

def fetch_wakamatsu(day):
    # Official cover path verified against the published 2026-12-02 link.
    url="https://www.wmb.jp/uploads/cdn/pdf/syussou/20_"+day.replace("-","")+"_1.pdf"
    try:
        linked=pdf_link(read_url(INDEX,2000000).decode("utf-8"),day)
        if linked:url=linked
    except Exception as e:print("Wakamatsu index unavailable",type(e).__name__)
    print("Wakamatsu cover URL",url,flush=True)
    raw=read_url(url,15000000)
    if not raw.startswith(b"%PDF-"):return None
    print("Wakamatsu PDF SHA256",hashlib.sha256(raw).hexdigest(),flush=True)
    # Poppler versions can reorder adjacent columns. Extract each cover
    # region independently using PDF coordinates, then combine only the
    # header/date and tide table (never the previous day's result page).
    for mode in (["-layout"],[],["-raw"]):
        out=subprocess.run(["pdftotext","-f","1","-l","1",*mode,"-","-"],input=raw,capture_output=True,check=True,timeout=20)
        text=unicodedata.normalize("NFKC",out.stdout.decode("utf-8"))
        result=parse_cover(text,day)
        print("Wakamatsu cover parsed",mode,bool(result),flush=True)
        if result:return dict(result,source_url=url)
        d=date.fromisoformat(day)
        print("Wakamatsu checks",{"date":bool(re.search(r"(?<!\d)"+str(d.month)+r"\s*月\s*"+str(d.day)+r"\s*日",text)),"year":bool(re.search(r"令\s*和\s*"+str(d.year-2018)+r"\s*年",text)),"venue":bool(re.search(r"若松\s*コード\s*20",text)),"types":re.findall(r"大潮|中潮|小潮|長潮|若潮",text),"high":re.findall(r"満潮\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text),"low":re.findall(r"干潮\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text)},flush=True)
    try:
        out=subprocess.run(["pdftotext","-f","1","-l","1","-bbox","-","-"],input=raw,capture_output=True,check=True,timeout=20)
        result=parse_bbox(out.stdout,day)
        print("Wakamatsu coordinate extraction",bool(result),flush=True)
        if result:return dict(result,source_url=url)
    except (ValueError,KeyError,subprocess.SubprocessError) as e:
        print("Wakamatsu coordinate extraction failed",type(e).__name__,flush=True)
    return None
