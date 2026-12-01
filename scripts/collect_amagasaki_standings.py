"""Opt-in acquisition of Amagasaki standings for local review, not publication."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit, parse_qs
from parse_amagasaki_standings import parse_standings
from build_qualification_feed import JST

URL="https://boatrace-amagasaki.jp/modules/raceinfo/?page=index_tokutenrank"
LIMIT=2_000_000

def allowed(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc in ("boatrace-amagasaki.jp","www.boatrace-amagasaki.jp") and u.path=="/modules/raceinfo/" and parse_qs(u.query)=={"page":["index_tokutenrank"]}

class RestrictedRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl): raise ValueError("unexpected redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def acquire(output,allow_download=False):
    if not allow_download: raise ValueError("confirm source usage conditions before enabling downloads")
    opener=build_opener(RestrictedRedirect())
    with opener.open(Request(URL,headers={"User-Agent":"MipikaLab/1.0 (standings validation)","Accept":"text/html"}),timeout=20) as response:
        if not allowed(response.geturl()) or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected response")
        body=response.read(LIMIT+1)
    if len(body)>LIMIT: raise ValueError("response too large")
    observed=datetime.now(JST)
    parsed=parse_standings(body)
    root=Path(output)
    root.mkdir(parents=True,exist_ok=True)
    path=root/(observed.strftime("%Y%m%dT%H%M%S%f")+".json")
    with path.open("x",encoding="utf-8") as f:
        json.dump(dict(observed_at=observed.isoformat(),source_url=URL,parsed=parsed),f,ensure_ascii=False,indent=2)
    return path

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,default=Path(".local/standings"))
    a=p.parse_args()
    if not a.allow_download:
        print("Dry run: "+URL+" (no request sent)")
    else:
        print(acquire(a.output,True))
