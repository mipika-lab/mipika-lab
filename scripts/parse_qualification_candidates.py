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

class ExpandedTables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables=[]; self.table=None; self.row=None; self.cell=None; self.depth=0; self.span=1; self.carry={}; self.row_index=0
    def handle_starttag(self, tag, attrs):
        if tag=="table":
            self.depth+=1
            if self.depth==1: self.table=[]; self.carry={}; self.row_index=0
        if self.depth!=1: return
        if tag=="tr": self.row=[]; self.row_index+=1
        if tag in ("td","th") and self.row is not None:
            self.cell=[]; self.span=max(1,min(24,int(dict(attrs).get("colspan","1") or "1"))); self.rowspan=max(1,min(24,int(dict(attrs).get("rowspan","1") or "1")))
    def handle_data(self, data):
        if self.depth==1 and self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        if self.depth==1:
            if tag in ("td","th") and self.cell is not None:
                while len(self.row) in self.carry and self.carry[len(self.row)][1]>=self.row_index:
                    self.row.append(self.carry[len(self.row)][0])
                value=norm("".join(self.cell))
                for _ in range(self.span):
                    if self.rowspan>1: self.carry[len(self.row)]=(value,self.row_index+self.rowspan-1)
                    self.row.append(value)
                self.cell=None
            if tag=="tr" and self.row is not None:
                while len(self.row) in self.carry and self.carry[len(self.row)][1]>=self.row_index:
                    self.row.append(self.carry[len(self.row)][0])
                self.table.append(self.row); self.row=None
            if tag=="table":
                self.tables.append(self.table); self.table=None
        if tag=="table" and self.depth: self.depth-=1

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

def extract(html, expanded=False):
    p=ExpandedTables() if expanded else Tables(); p.feed(html)
    candidates=[]
    for table in p.tables:
        mapping=None; rows=[]; rejected=0; samples=[]; combined=False; penalty_index=None
        for cells in table:
            found={k:[i for i,c in enumerate(cells) if c in names] for k,names in ALIASES.items()}
            if not found["registration"]:
                found["registration"]=[i for i,c in enumerate(cells) if ("登録番号" in c or "登番" in c) and "選手名" in c]
            if not found["points"]:
                found["points"]=[i for i,c in enumerate(cells) if c=="得減点"]
            if all(len(v)==1 for v in found.values()):
                mapping={k:v[0] for k,v in found.items()}
                combined=cells[mapping["points"]]=="得減点"
                penalty_index=cells.index("減点") if "減点" in cells else None
                continue
            if mapping is None or not cells: continue
            # Kojima has a second header row under its combined gross/penalty/net column.
            if combined and cells[:3]==["得点","減点","計"] and all(re.fullmatch(r"初日|\d+日目|最終日",c) for c in cells[3:]): continue
            if all(re.fullmatch(r"\d+日目|得点|減点|計|得点計|(?:初日|\d+日目)+",c) for c in cells): continue
            try:
                v={k:cells[i] for k,i in mapping.items()}
                regs=re.findall(r"(?<!\d)\d{4}(?!\d)",v["registration"])
                if len(regs)!=1 or not re.fullmatch(r"\d+",v["starts"]): raise ValueError()
                if v["rate"] in {"賞除","賞典除外","帰郷"} or "賞典除外" in cells or ("途中帰郷" in cells and v["rate"] in {"--","-"} and v["points"] in {"--","-"}):
                    rows.append(dict(registration=int(regs[0]),points=None,starts=int(v["starts"]),published_rate=None,excluded_candidate=True)); continue
                if not re.fullmatch(r"-?\d+",v["points"]): raise ValueError()
                v["registration"]=regs[0]
                reg,points,starts=int(v["registration"]),int(v["points"]),int(v["starts"])
                rate=Decimal(v["rate"])
                if not 0<=starts<=30 or not rate.is_finite(): raise ValueError()
                if starts==0:
                    if points!=0 or rate!=0: raise ValueError()
                else:
                    if combined:
                        gross_raw,penalty_raw,net_raw=cells[mapping["points"]:mapping["points"]+3]
                        gross,net=int(gross_raw),int(net_raw)
                        penalty=0 if penalty_raw in {"--","-",""} and gross==net else int(penalty_raw)
                        if penalty<0 or gross-penalty!=net: raise ValueError()
                        points=net
                    elif abs(rate-Decimal(points)/starts)>Decimal("0.0101") and penalty_index is not None:
                        penalty=int(cells[penalty_index])
                        if penalty<0: raise ValueError()
                        points-=penalty
                    if abs(rate-Decimal(points)/starts)>Decimal("0.0101"): raise ValueError()
                rows.append(dict(registration=reg,points=points,starts=starts,published_rate=str(rate)))
            except (ValueError,IndexError,InvalidOperation,TypeError):
                rejected+=1
                if len(samples)<4: samples.append([c[:45] for c in cells[:12]])
        if mapping is not None:
            candidates.append(dict(rows=rows,rejected=rejected,rejected_samples=samples,duplicate_ids=len({r["registration"] for r in rows})!=len(rows)))
    headers=[]
    for table in p.tables:
        for cells in table:
            if any("得点率" in c or "登録番号" in c or c=="登番" for c in cells):
                headers.append([c[:60] for c in cells[:25]])
    return {"status":"candidate" if len(candidates)==1 and candidates[0]["rows"] else "ambiguous" if candidates else "no_matching_table","candidates":candidates,"header_diagnostics":headers[:12],"complete":False,"rules_verified":False}

def extract_paired_results(html):
    """Tokoname: count nonblank individual result cells in the nested table."""
    from bs4 import BeautifulSoup
    candidates=[]
    soup=BeautifulSoup(html,"html.parser")
    for table in soup.find_all("table"):
        if "group1" not in table.get("class",[]):continue
        tr=table.find_all("tr",recursive=True)
        cells=lambda r:[norm(c.get_text()) for c in r.find_all(["td","th"],recursive=False)]
        if len(tr)<3 or cells(tr[0])!=["順位","級別/登録番号/支部選手名","得点率","得点","減点","早見"] or cells(tr[1])!=["節間成績"]:continue
        rows=[]; rejected=0; samples=[]
        data=tr[2:]
        for i in range(0,len(data),2):
            try:
                rank,regcell,rate_raw,points_raw,penalty,*early=cells(data[i])
                if len(early)!=2 or not re.fullmatch(r"\d+",rank):raise ValueError()
                match=re.match(r"^[AB][12](\d{4})/",regcell)
                if not match:raise ValueError()
                nested=data[i+1].find_all("table",class_="setsukan_table")
                if len(nested)!=1:raise ValueError()
                marks=[norm(c.get_text()) for c in nested[0].find_all("td")]
                marks=[m for m in marks if m]
                if not marks or not all(re.fullmatch(r"[1-6]",m) for m in marks):raise ValueError()
                starts=len(marks); points=int(points_raw); rate=Decimal(rate_raw)
                if not 1<=starts<=30 or not rate.is_finite() or abs(rate-Decimal(points)/starts)>Decimal("0.0101"):raise ValueError()
                if penalty and (not penalty.isdigit() or int(penalty)<0):raise ValueError()
                rows.append(dict(registration=int(match.group(1)),points=points,starts=starts,published_rate=str(rate)))
            except (ValueError,IndexError,InvalidOperation,TypeError):
                rejected+=1
                if len(samples)<4:samples.append(cells(data[i])[:12])
        candidates.append(dict(rows=rows,rejected=rejected,rejected_samples=samples,duplicate_ids=len({r["registration"] for r in rows})!=len(rows)))
    return {"status":"candidate" if len(candidates)==1 and candidates[0]["rows"] else "no_matching_table","candidates":candidates,"header_diagnostics":[],"complete":False,"rules_verified":False}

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
        try:
            report[f.stem]=extract_paired_results(html) if f.stem=="08" else extract(html)
            if report[f.stem]["status"]!="candidate" or any(c["rejected"] or c["duplicate_ids"] for c in report[f.stem]["candidates"]):
                alternate=extract(html,expanded=True)
                if alternate["status"]=="candidate": report[f.stem]=alternate
                else: report[f.stem]["expanded_header_diagnostics"]=alternate["header_diagnostics"]
        except Exception as e: report[f.stem]={"status":"parse_error","error":str(e)[:200]}
    (a.folder/"parsed-candidates.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    for v,r in report.items():
        print(v,r["status"],"counts",[(len(c["rows"]),c["rejected"],c["duplicate_ids"]) for c in r.get("candidates",[])])
        print("HEADERS",v,json.dumps(r.get("header_diagnostics",[]),ensure_ascii=False))
        print("EXPANDED_HEADERS",v,json.dumps(r.get("expanded_header_diagnostics",[]),ensure_ascii=False))
        print("REJECTED",v,json.dumps([c.get("rejected_samples",[]) for c in r.get("candidates",[])],ensure_ascii=False))
if __name__=="__main__": main()
