"""Parse published racecourse tide tables; never invent missing extrema."""
import re
from html.parser import HTMLParser
from datetime import date

class Rows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]; self.cell=None
        elif tag=="td" and self.row is not None: self.cell=[]
    def handle_data(self,s):
        if self.cell is not None: self.cell.append(s)
    def handle_endtag(self,tag):
        if tag=="td" and self.cell is not None:
            self.row.append("".join(self.cell).strip()); self.cell=None
        elif tag=="tr" and self.row is not None:
            self.rows.append(self.row); self.row=None; self.cell=None

def parse_table(html,venue,day):
    target=date.fromisoformat(day)
    p=Rows(); p.feed(html)
    result=[]
    for r in p.rows:
        if venue==14 and len(r)==4:
            m=re.fullmatch(r"(\d{1,2})/(\d{1,2})[月火水木金土日]?",r[0])
            if not m or tuple(map(int,m.groups()))!=(target.month,target.day): continue
            tide,low,high=r[1:]; heights=(None,None)
        elif venue==19 and len(r)==5:
            if r[0]!=target.strftime("%Y/%m/%d"): continue
            low,lh,high,hh=r[1:]; tide=None
            if not all(re.fullmatch(r"\d+(?:\.\d+)?m",x) for x in (lh,hh)): continue
            heights=tuple(round(float(x[:-1])*100) for x in (lh,hh))
        elif venue==24 and len(r)==5:
            if r[0]!=f"{target.month}月{target.day}日": continue
            _,low,high,tide=r[1:]; heights=(None,None)
        else: continue
        if tide is not None and tide not in ("大潮","中潮","小潮","長潮","若潮"): continue
        if not all(re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d",x) for x in (low,high)): continue
        extrema=[dict(kind=k,at=day+"T"+t.zfill(5)+":00+09:00",height_cm=h) for k,t,h in zip(("low","high"),(low,high),heights)]
        result.append(dict(date=day,venue=venue,tide_type=tide,extrema=extrema))
    return result[0] if len(result)==1 else None
