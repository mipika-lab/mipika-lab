"""Parse official finish and actual start tables for any program."""
import re
import unicodedata
from bs4 import BeautifulSoup
from audit_result_weather_official_v2 import RaceIdentity

def parse(html, program):
    day,v,n=program["date"],program["venue"],program["race"]
    identity=RaceIdentity()
    identity.feed(html)
    # During live racing the header also includes links to unfinished races.
    # Require the requested identity and reject foreign dates/venues.
    # The collector checks the exact response URL; roster and payout checks below
    # independently verify that the returned result belongs to the program.
    expected_identity=dict(rno=[str(n)],jcd=[f"{v:02d}"],hd=[day.replace("-","")])
    if identity.selected.count(expected_identity)!=1 or any(
        item.get("jcd")!=expected_identity["jcd"] or item.get("hd")!=expected_identity["hd"]
        or item.get("rno") not in [[str(i)] for i in range(1,13)]
        for item in identity.selected
    ):
        raise ValueError(f"Race identity mismatch: expected={expected_identity!r}; selected={identity.selected!r}")
    soup=BeautifulSoup(html,"html.parser")
    def norm(s): return unicodedata.normalize("NFKC",s.strip())
    expected={int(e["lane"]):str(e["registration"]) for e in program["entries"]}
    entries={}
    for table in soup.find_all("table"):
        header=table.find("tr")
        if not header or [c.get_text(strip=True) for c in header.find_all(["th","td"])][:3]!=["着","枠","ボートレーサー"]: continue
        for tr in table.find_all("tr"):
            cells=[norm(c.get_text(" ",strip=True)) for c in tr.find_all("td",recursive=False)]
            if len(cells)<3: continue
            if not re.fullmatch("[1-6]",cells[1]): continue
            lane=int(cells[1])
            if lane in entries or lane not in expected or not re.search(r"(?<!\d)"+re.escape(expected[lane])+r"(?!\d)",cells[2]):
                raise ValueError("Registration mismatch")
            entries[lane]=dict(lane=lane,registration=expected[lane],finish=int(cells[0]) if cells[0] in "123456" and len(cells[0])==1 else None,finish_status=cells[0],st=None,start_status="absent")
    if set(entries)!=set(range(1,7)): raise ValueError("Incomplete result")
    seen=set()
    for node in soup.select(".table1_boatImage1"):
        number=node.select_one(".table1_boatImage1Number")
        timing=node.select_one(".table1_boatImage1TimeInner")
        if number is None or timing is None: raise ValueError("Incomplete start")
        lane=int(norm(number.get_text(strip=True)))
        parts=norm(timing.get_text(" ",strip=True)).split()
        if lane not in entries or lane in seen or not parts or not re.fullmatch(r"(?:F|L)?\.\d{2}",parts[0]):
            raise ValueError("Invalid start")
        seen.add(lane)
        raw=parts[0]
        entries[lane].update(course=len(seen),start_raw=raw,start_status=raw[0] if raw[0] in "FL" else "normal",st=None if raw[0] in "FL" else float(raw))
    if len(seen)<2 or any(e["finish"] is not None and lane not in seen for lane,e in entries.items()):
        raise ValueError("Incomplete start order")
    trifecta=[]
    for tbody in soup.find_all("tbody"):
        rows=tbody.find_all("tr")
        if not rows: continue
        for tr in rows:
            cells=tr.find_all(["th","td"],recursive=False)
            if not cells: continue
            label=norm(cells[0].get_text(strip=True))
            if label!="3連単": continue
            if len(cells)<3 or len(cells)>4: raise ValueError("Unexpected trifecta layout")
            combo=re.sub(r"\s+","",norm(cells[1].get_text(" ",strip=True)))
            amount=re.sub(r"[,¥￥円\s]","",norm(cells[2].get_text(strip=True)))
            if not re.fullmatch(r"[1-6]-[1-6]-[1-6]",combo) or len(set(combo.split("-")))!=3 or not amount.isdigit() or int(amount)<=0:
                raise ValueError("Unverified trifecta payout")
            trifecta.append(dict(combination=combo,payout=int(amount),status="established"))
    if len(trifecta)!=1: raise ValueError("Missing or ambiguous trifecta payout")
    ranked=[e["lane"] for e in sorted((e for e in entries.values() if e["finish"] in (1,2,3)),key=lambda e:e["finish"])]
    if len(ranked)!=3 or "-".join(map(str,ranked))!=trifecta[0]["combination"]: raise ValueError("Trifecta and finish mismatch")
    return dict(trifecta=trifecta[0],date=day,venue=v,race=n,meeting_day=program.get("meeting_day"),meeting_title=program.get("meeting_title"),entries=list(entries.values()))
