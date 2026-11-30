import re
import unicodedata
from urllib.request import Request, urlopen
from datetime import date
try:
    from .collect_deadlines import Rows
except ImportError:
    from collect_deadlines import Rows

def parse_refunds(html):
    parser = Rows()
    parser.feed(html)
    rows = parser.rows
    headers = [i for i,r in enumerate(rows) if r == ["着","枠","ボートレーサー","レースタイム"]]
    refunds = [i for i,r in enumerate(rows) if r == ["返還"]]
    if len(headers)!=1 or len(refunds)!=1:
        raise ValueError("Official result or refund section not recognized")
    statuses = {}
    for row in rows[headers[0]+1:]:
        if len(row)!=4 or not re.fullmatch("[1-6]",row[1]):
            break
        boat = int(row[1])
        if boat in statuses:
            raise ValueError("Duplicate result boat")
        statuses[boat] = unicodedata.normalize("NFKC",row[0]).strip()
    if set(statuses)!=set(range(1,7)):
        raise ValueError("Incomplete result table")
    i=refunds[0]+1
    if i>=len(rows) or len(rows[i])!=1:
        raise ValueError("Missing refund value")
    value=unicodedata.normalize("NFKC",rows[i][0]).strip()
    if value in ("","-","—","なし"):
        boats=[]
    elif re.fullmatch(r"[1-6](?:\s+[1-6])*",value):
        boats=sorted(set(map(int,value.split())))
    else:
        raise ValueError("Unrecognized refund value")
    if any(statuses[b] in ("F","欠","L") and b not in boats for b in statuses):
        raise ValueError("Result status and refund row disagree")
    return {"refund_boats":boats,"statuses":statuses}

def fetch_refunds(day, venue, race):
    day=date.fromisoformat(day)
    if not 1<=venue<=24 or not 1<=race<=12:
        raise ValueError("Invalid race")
    url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?rno={race}&jcd={venue:02d}&hd={day:%Y%m%d}"
    with urlopen(Request(url,headers={"User-Agent":"MipikaLabSchedule/1.0"}),timeout=20) as response:
        result=parse_refunds(response.read().decode("utf-8"))
    return {**result,"source":url}
