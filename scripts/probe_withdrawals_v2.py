"""Inspect official result rows before defining withdrawal parsing rules."""
from urllib.request import Request, urlopen
from collect_deadlines import Rows
import json

def main():
    for venue, race in [(3,8),(3,11),(6,5),(7,10)]:
        url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?rno={race}&jcd={venue:02d}&hd=20261128"
        with urlopen(Request(url,headers={"User-Agent":"MipikaLabSchedule/1.0"}),timeout=20) as response:
            parser=Rows()
            parser.feed(response.read().decode("utf-8"))
        print(json.dumps({"venue":venue,"race":race,"url":url,"rows":parser.rows},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
