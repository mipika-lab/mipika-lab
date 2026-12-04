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
    if not re.search(r"令\s*和\s*"+str(d.year-2018)+r"(?!\d)\s*年",text): return None
    if not re.search(r"若松\s*コード\s*20",text): return None
    types=re.findall(r"大潮|中潮|小潮|長潮|若潮",text)
    if len(types)!=1:return None
    extrema=[]
    for label,kind in (("満潮","high"),("干潮","low")):
        matches=re.findall(r"\s*".join(label)+r"\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text)
        if len(matches)!=1:return None
        h,m=map(int,matches[0])
        if h>23 or m>59:return None
        extrema.append(dict(kind=kind,at=f"{day}T{h:02d}:{m:02d}:00+09:00",height_cm=None))
    if extrema[0]["at"]==extrema[1]["at"]:return None
    return dict(date=day,venue=20,tide_type=types[0],extrema=extrema)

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
    for mode in (["-layout"],[],["-raw"]):
        out=subprocess.run(["pdftotext","-f","1","-l","1",*mode,"-","-"],input=raw,capture_output=True,check=True,timeout=20)
        text=unicodedata.normalize("NFKC",out.stdout.decode("utf-8"))
        result=parse_cover(text,day)
        print("Wakamatsu cover parsed",mode,bool(result),flush=True)
        if result:return dict(result,source_url=url)
        d=date.fromisoformat(day)
        print("Wakamatsu checks",{"date":bool(re.search(r"(?<!\d)"+str(d.month)+r"\s*月\s*"+str(d.day)+r"\s*日",text)),"year":bool(re.search(r"令\s*和\s*"+str(d.year-2018)+r"\s*年",text)),"venue":bool(re.search(r"若松\s*コード\s*20",text)),"types":re.findall(r"大潮|中潮|小潮|長潮|若潮",text),"high":re.findall(r"満潮\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text),"low":re.findall(r"干潮\s*(\d{1,2})\s*時\s*(\d{2})\s*分",text)},flush=True)
    return None
