"""Diagnostic extraction only: no inferred eligibility, rules or meeting identity."""
import re
import unicodedata
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import argparse

def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables=[]; self.table=None; self.row=None; self.cell=None; self.depth=0
    def handle_starttag(self, tag, attrs):
        if tag=="table":
            self.depth+=1
            if self.depth==1: self.table=[]
        if self.depth!=1: return
        if tag=="tr": self.row=[]
        if tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self, data):
        if self.depth==1 and self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        if self.depth==1:
            if tag in ("td","th") and self.cell is not None:
                self.row.append(norm("".join(self.cell))); self.cell=None
            if tag=="tr" and self.row is not None:
                self.table.append(self.row); self.row=None
            if tag=="table":
                self.tables.append(self.table); self.table=None
        if tag=="table" and self.depth: self.depth-=1

ALIASES={"registration":{"登録番号","登録","登番"},"rate":{"得点率"},"points":{"得点","総得点"},"starts":{"出走回数","出走数","走数"}}

def extract(html):
    p=Tables(); p.feed(html)
    candidates=[]
    for table in p.tables:
        mapping=None; rows=[]; rejected=0
        for cells in table:
            found={k:[i for i,c in enumerate(cells) if c in names] for k,names in ALIASES.items()}
            if all(len(v)==1 for v in found.values()):
                mapping={k:v[0] for k,v in found.items()}; continue
            if mapping is None or not cells: continue
            try:
                v={k:cells[i] for k,i in mapping.items()}
                if not re.fullmatch(r"\d{4}",v["registration"]) or not re.fullmatch(r"-?\d+",v["points"]) or not re.fullmatch(r"\d+",v["starts"]): raise ValueError()
                reg,points,starts=int(v["registration"]),int(v["points"]),int(v["starts"])
                rate=Decimal(v["rate"])
                if not 1<=starts<=30 or not rate.is_finite() or abs(rate-Decimal(points)/starts)>Decimal("0.0101"): raise ValueError()
                rows.append(dict(registration=reg,points=points,starts=starts,published_rate=str(rate)))
            except (ValueError,IndexError,InvalidOperation): rejected+=1
        if rows:
            candidates.append(dict(rows=rows,rejected=rejected,duplicate_ids=len({r["registration"] for r in rows})!=len(rows)))
    headers=[]
    for table in p.tables:
        for cells in table:
            if any("得点率" in c or "登録番号" in c or c=="登番" for c in cells):
                headers.append([c[:60] for c in cells[:25]])
    return {"status":"candidate" if len(candidates)==1 else "ambiguous" if candidates else "no_matching_table","candidates":candidates,"header_diagnostics":headers[:12],"complete":False,"rules_verified":False}

def main():
    p=argparse.ArgumentParser(); p.add_argument("folder",type=Path); a=p.parse_args()
    report={}
    for f in sorted(a.folder.glob("[0-9][0-9].html")):
        raw=f.read_bytes()
        for enc in ("utf-8","cp932","euc_jp"):
            try: html=raw.decode(enc); break
            except UnicodeError: pass
        else:
            report[f.stem]={"status":"encoding_error"}; continue
        try: report[f.stem]=extract(html)
        except Exception as e: report[f.stem]={"status":"parse_error","error":str(e)[:200]}
    (a.folder/"parsed-candidates.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    for v,r in report.items():
        print(v,r["status"],"counts",[(len(c["rows"]),c["rejected"],c["duplicate_ids"]) for c in r.get("candidates",[])])
        print("HEADERS",v,json.dumps(r.get("header_diagnostics",[]),ensure_ascii=False))
if __name__=="__main__": main()
