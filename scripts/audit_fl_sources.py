"""Bounded nationwide official-source discovery. Discovery is not penalty evidence."""
import argparse, concurrent.futures, datetime as dt, json, re, unicodedata, subprocess, tempfile, hashlib
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit,quote
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup

# Explicit venue identities: no positional insertion or overrides.
SITES={
 1:"https://www.kiryu-kyotei.com/modules/pdf/?page=index_syussoupdf",
 2:"https://www.boatrace-toda.jp/",
 3:"https://www.boatrace-edogawa.com/modules/pdf/syussou_pdf.php",
 4:"https://www.heiwajima.gr.jp/s_pdf/s_pdf.htm",
 5:"https://www.boatrace-tamagawa.com/modules/raceinfo/?page=index_pdf",
 6:"https://www.boatrace-hamanako.jp/modules/raceinfo/?page=index_pdf",
 7:"https://www.gamagori-kyotei.com/sp/01pdf/01pdf.htm",
 8:"https://www.boatrace-tokoname.jp/modules/raceinfo/?page=index_pdf",
 9:"https://boatrace-tsu.com/modules/raceinfo/?page=index_pdf",
 10:"https://boatrace-mikuni.jp/modules/raceinfo/?page=index_pdf",
 11:"https://www.boatrace-biwako.jp/modules/raceinfo/?page=index_pdf",
 12:"https://www.boatrace-suminoe.jp/s_pdf/s_pdf.htm",
 13:"https://www.boatrace-amagasaki.jp/modules/raceinfo/?page=index_pdf",
 14:"https://www.n14.jp/modules/raceinfo/?page=index_pdf",
 15:"https://www.marugameboat.jp/s_pdf/date.htm",
 16:"https://www.kojimaboat.jp/",
 17:"https://www.boatrace-miyajima.com/paper.html",
 18:"https://www.boatrace-tokuyama.jp/modules/raceinfo/?page=index_pdf",
 19:"https://www.boatrace-shimonoseki.jp/modules/raceinfo/?page=index_pdf",
 20:"https://www.wmb.jp/",
 21:"https://www.boatrace-ashiya.com/modules/raceinfo/?lt=&page=index_pdf",
 22:"https://www.boatrace-fukuoka.com/modules/pdf/",
 23:"https://www.boatrace-karatsu.jp/sp/index.php?page=raceinfo-marutoku",
 24:"https://www.omurakyotei.jp/pdf/",
}
HEADING=re.compile(r"(?:F[・･/／]?L|フライング(?:・出遅れ)?|F)(?:休み)?(?:の)?未消化(?:選手|レーサー)?")
def compact(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))
def same_host(a,b):return urlsplit(a).hostname.removeprefix("www.")==urlsplit(b).hostname.removeprefix("www.")
def normalized_url(url):
    u=urlsplit(url)
    return urlunsplit((u.scheme,u.netloc,quote(u.path,safe="/%:@!$&'()*+,;=-._~"),quote(u.query,safe="%=&?/:;+,-._~"),""))

def document_date(url):
    path=urlsplit(url).path
    for match in re.finditer(r"(?<!\d)(20\d{6})(?!\d|[0-9]{0,6}$)",path):
        try:return dt.datetime.strptime(match[1],"%Y%m%d").date()
        except ValueError:pass
    # Some official filenames append race/meeting codes directly.
    for match in re.finditer(r"(?<!\d)(20\d{6})",path):
        try:return dt.datetime.strptime(match[1],"%Y%m%d").date()
        except ValueError:pass
    return None

def priority(item,today=None):
    today=today or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    date=document_date(item["url"])
    # Today, tomorrow, then recent past; undated indexes remain discoverable.
    distance=(date-today).days if date else None
    rank=0 if distance==0 else 1 if distance==1 else 2 if distance is None else 3 if distance<0 else 4
    return (rank,abs(distance or 0),item["format"]!="pdf")

def links(html,base):
    soup=BeautifulSoup(html,"html.parser")
    candidates={}
    for a in soup.select("a[href]"):
        url=normalized_url(urljoin(base,a["href"]))
        label=compact(a.get_text(" ",strip=True)+" "+" ".join(i.get("alt","") for i in a.select("img"))+" "+a.get("title",""))
        u=urlsplit(url)
        if u.scheme!="https" or not u.hostname or not same_host(url,base):continue
        pdf=u.path.lower().endswith(".pdf")
        signal=label+" "+u.path+" "+u.query
        if re.search(r"calendar|cashless|banner|access|schedule|年間|広告|ポスター|アクセス|キャッシュレス",signal,re.I):continue
        if not (HEADING.search(label) or re.search(r"出走表|出走予定|予想紙|番組表|競走情報|syussou|shusso|syusso|bangumihyo|racecard|index_pdf|s_pdf|yosou",signal,re.I) or (pdf and document_date(url))):continue
        # Ignore cache-busting query strings for PDF identity only.
        key=(u.hostname.removeprefix("www."),u.path,"" if pdf else u.query)
        candidates.setdefault(key,dict(url=url,label=label,format="pdf" if pdf else "html"))
    return sorted(candidates.values(),key=priority)[:20]

def get(url,limit=2000000):
    with urlopen(Request(normalized_url(url),headers={"User-Agent":"MipikaLabResearch/1.0"}),timeout=12) as res:
        final=res.geturl()
        if urlsplit(final).scheme!="https" or not same_host(final,url):raise ValueError("redirect outside source host")
        raw=res.read(limit+1)
    if len(raw)>limit:raise ValueError("response too large")
    return raw,final
def inspect_document(url):
    r=dict(url=url,status="unverified",complete=False)
    try:
        raw,final=get(url,12000000)
        r.update(source_url=final,sha256=hashlib.sha256(raw).hexdigest())
        if raw.startswith(b"%PDF-"):
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"document.pdf";p.write_bytes(raw)
                content=subprocess.run(["pdftotext","-layout","-f","1","-l","8",str(p),"-"],capture_output=True,check=True,timeout=20).stdout.decode("utf-8")
            r["format"]="pdf"
        else:
            soup=BeautifulSoup(raw,"html.parser")
            content=soup.get_text("\n",strip=True)
            r.update(format="html",links=links(raw,final))
        hits=[]
        lines=content.splitlines()
        for i,line in enumerate(lines):
            if HEADING.search(compact(line)):
                hits.append(dict(line=i+1,context="\n".join(lines[max(0,i-1):i+4])[:1200]))
        r.update(status="heading_candidate" if hits else "no_heading_detected",heading_context=hits[:10])
    except Exception as exc:r["error"]=str(exc)[:200]
    return r

def inspect(venue,url):
    result=dict(venue=venue,seed_url=url,status="unverified",complete=False,rows=[])
    try:
        raw,final=get(url)
        soup=BeautifulSoup(raw,"html.parser")
        heading=bool(HEADING.search(compact(soup.get_text(" ",strip=True))))
        result.update(source_url=final,heading_detected=heading,links=links(raw,final),status="heading_candidate" if heading else "index_discovered",observed_at=dt.datetime.now(dt.timezone.utc).isoformat())
        queue=result["links"][:]
        seen={normalized_url(final),normalized_url(url)};docs=[];pdf_seen=set()
        while queue and len(docs)<6:
            item=queue.pop(0);target=item["url"]
            if target in seen:continue
            seen.add(target)
            if item["format"]=="pdf":
                key=(urlsplit(target).hostname.removeprefix("www."),urlsplit(target).path)
                if key in pdf_seen:continue
                pdf_seen.add(key)
            doc=inspect_document(target);docs.append(doc)
            if doc.get("format")=="html":queue.extend(doc.get("links",[]))
            queue.sort(key=priority)
        result["documents"]=docs
    except Exception as e:result["error"]=str(e)[:200]
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda x:inspect(*x),SITES.items()))
    assert set(SITES)==set(range(1,25))
    assert len({urlsplit(u).hostname.removeprefix("www.") for u in SITES.values()})==24
    assert len(results)==24
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
    for r in results:print(r["venue"],r["status"],len(r.get("links",[])),[(d["status"],d["url"]) for d in r.get("documents",[])],r.get("error",""),flush=True)
if __name__=="__main__":main()
