"""Extract scheduled deadlines from official race-index HTML; fail closed."""
import re
from html.parser import HTMLParser

class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.row=None
        self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]
        elif tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell=None
        elif tag=="tr" and self.row is not None:
            self.rows.append(self.row)
            self.row=None
            self.cell=None

def parse(html):
    parser=Rows()
    parser.feed(html)
    result={}
    for i,row in enumerate(parser.rows[:-1]):
        if row == ['レース']+[f'{n}R' for n in range(1,13)]:
            values=parser.rows[i+1]
            if len(values)!=13 or values[0]!='締切予定時刻': continue
            if not all(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',v) for v in values[1:]):
                raise ValueError('unknown or cancelled deadline; do not overwrite')
            return dict(enumerate(values[1:],1))
    for row in parser.rows:
        if len(row)<2: continue
        m=re.fullmatch(r"(1[0-2]|[1-9])R",row[0])
        if not m: continue
        times=re.findall(r"(?<![0-9])(?:[01][0-9]|2[0-3]):[0-5][0-9](?![0-9])",row[1])
        if len(times)!=1: continue
        race=int(m[1])
        if race in result: raise ValueError("duplicate race")
        result[race]=times[0]
    if set(result)!=set(range(1,13)):
        raise ValueError("incomplete deadline table; do not overwrite")
    return result

if __name__=="__main__":
    import sys
    from pathlib import Path
    import json
    print(json.dumps(parse(Path(sys.argv[1]).read_text(encoding="utf-8")),ensure_ascii=False))
