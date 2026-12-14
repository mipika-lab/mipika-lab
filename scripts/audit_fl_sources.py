"""Bounded nationwide official-source discovery. Discovery is not penalty evidence."""
import argparse, concurrent.futures, datetime as dt, json, re, unicodedata
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup

HOSTS=["kiryu-kyotei.com","boatrace-toda.jp","boatrace-edogawa.com","heiwajima.gr.jp","boatrace-tamagawa.com","boatrace-hamanako.jp","gamagori-kyotei.com","boatrace-tokoname.jp","boatrace-tsu.com","mikuni.gr.jp","boatrace-biwako.jp","boatrace-suminoe.jp","boatrace-amagasaki.jp","marugameboat.jp","boatrace-kojima.jp","boatrace-miyajima.com","boatrace-tokuyama.jp","boatrace-shimonoseki.jp","wmb.jp","boatrace-ashiya.com","boatrace-karatsu.jp","boatrace-fukuoka.com","boatrace-omura.jp"]
# Naruto is venue 14; Marugame 15. Maintain explicit numeric mapping.
HOSTS.insert(13,"n14.jp")
SITES={i+1:"https://www."+host+"/" for i,host in enumerate(HOSTS)}
SITES.update({9:"https://boatrace-tsu.com/modules/raceinfo/?page=index_pdf",21:"https://www.boatrace-karatsu.jp/sp/index.php?page=raceinfo-marutoku",22:"https://www.boatrace-fukuoka.com/modules/pdf/"})
HEADING=re.compile(r"(?:F[・･/／]?L|フライング(?:・出遅れ)?|F)(?:休み)?(?:の)?未消化(?:選手|レーサー)?")
def compact(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))
def same_host(a,b):return urlsplit(a).hostname.removeprefix("www.")==urlsplit(b).hostname.removeprefix("www.")
def links(html,base):
    soup=BeautifulSoup(html,"html.parser")
    candidates=[]
    for a in soup.select("a[href]"):
        url=urljoin(base,a["href"]); label=compact(a.get_text(" ",strip=True))
        if urlsplit(url).scheme!="https" or not same_host(url,base):continue
        if HEADING.search(label) or re.search(r"出走表|出走予定|予想紙|PDF|競走情報",label,re.I):
            candidates.append(dict(url=url,label=label,format="pdf" if urlsplit(url).path.lower().endswith(".pdf") else "html"))
    return list({r["url"]:r for r in candidates}.values())[:20]
def get(url):
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabResearch/1.0"}),timeout=12) as res:
        final=res.geturl()
        if urlsplit(final).scheme!="https" or not same_host(final,url):raise ValueError("redirect outside source host")
        raw=res.read(2000001)
    if len(raw)>2000000:raise ValueError("response too large")
    return raw,final
def inspect(venue,url):
    result=dict(venue=venue,seed_url=url,status="unverified",complete=False,rows=[])
    try:
        raw,final=get(url)
        soup=BeautifulSoup(raw,"html.parser")
        heading=bool(HEADING.search(compact(soup.get_text(" ",strip=True))))
        result.update(source_url=final,heading_detected=heading,links=links(raw,final),status="heading_candidate" if heading else "index_discovered",observed_at=dt.datetime.now(dt.timezone.utc).isoformat())
    except Exception as e:result["error"]=str(e)[:200]
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda x:inspect(*x),SITES.items()))
    assert len(results)==24
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
    for r in results:print(r["venue"],r["status"],len(r.get("links",[])),r.get("error",""),flush=True)
if __name__=="__main__":main()
