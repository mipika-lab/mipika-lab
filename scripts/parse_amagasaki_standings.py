"""Parse saved Amagasaki official standings HTML locally. No network or publication."""
import re
import datetime as dt
import json
import unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
import argparse
from decimal import Decimal

def norm(s):
    return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))

def parse_standings(html):
    soup=BeautifulSoup(html,"html.parser")
    page=norm(soup.get_text(" ",strip=True))
    dates=re.findall(r"更新日[:：](\d{4})年(\d{1,2})月(\d{1,2})日",page)
    if len(set(dates))!=1: raise ValueError("missing or ambiguous update date")
    day=dt.date(*map(int,dates[0])).isoformat()
    required=["順位","登録番号","得点率","得点","減点","出走回数","備考"]
    candidates=[]
    for table in soup.find_all("table"):
        mapping=None
        rows=[]
        for tr in table.find_all("tr"):
            cells=tr.find_all(["th","td"],recursive=False)
            vals=[norm(c.get_text(" ",strip=True)) for c in cells]
            if all(k in vals for k in required):
                if len(set(vals))!=len(vals): raise ValueError("ambiguous headers")
                mapping={k:vals.index(k) for k in required}
                continue
            if mapping is None or not vals: continue
            if len(vals)<=max(mapping.values()): raise ValueError("incomplete standings row")
            v={k:vals[i] for k,i in mapping.items()}
            if not re.fullmatch(r"\d{4}",v["登録番号"]): raise ValueError("invalid registration")
            if not re.fullmatch(r"-?\d+",v["得点"]) or not re.fullmatch(r"\d+",v["出走回数"]): raise ValueError("invalid scores")
            points,starts=int(v["得点"]),int(v["出走回数"])
            if starts<1 or starts>30: raise ValueError("invalid starts")
            rate=Decimal(v["得点率"])
            if not rate.is_finite() or abs(rate-Decimal(points)/starts)>Decimal("0.0051"): raise ValueError("rate mismatch")
            # Never infer eligibility from a blank or unfamiliar note.
            rows.append(dict(registration=int(v["登録番号"]),points=points,starts=starts,published_rate=str(rate),published_rank=v["順位"],penalty_raw=v["減点"],note=v["備考"]))
        if mapping is not None and rows: candidates.append(rows)
    if len(candidates)!=1: raise ValueError("missing or ambiguous standings")
    rows=candidates[0]
    if len({r["registration"] for r in rows})!=len(rows): raise ValueError("duplicate registrations")
    return dict(venue=13,source="official_amagasaki_saved_html",data_date=day,phase="qualification_finished" if "予選最終日終了時点のデータを表示しています" in page else "unverified",rows=rows,complete=False,rules_verified=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("html",type=Path)
    a=p.parse_args()
    print(json.dumps(parse_standings(a.html.read_bytes()),ensure_ascii=False,indent=2))
