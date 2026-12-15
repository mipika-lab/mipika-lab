"""Fetch official current motor cycle dates. Amagasaki pilot; no historical inference."""
import argparse
import datetime as dt
import json
import re
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = {
    10: ("https://www.boatrace-mikuni.jp/sp/index.php?page=datafile-motorrank",),
    12: ("https://www.boatrace-suminoe.jp/asp/suminoe/contents/01history/ranking_motor.php",),
    19: ("https://www.boatrace-shimonoseki.jp/modules/datafile/",),
    20: ("https://www.wmb.jp/sp/index.php?page=datafile-motorrank",),
    3: ("https://www.boatrace-edogawa.com/sp/index.php?page=raceinfo-motor_seiseki",),
    9: ("https://www.boatrace-tsu.com/sp/index.php?page=datafile-motorrank&select=1",),
    15: ("https://www.marugameboat.jp/asp/htmlmade/marugame/motor/motor01.htm",),
    23: ("https://www.boatrace-karatsu.jp/sp/index.php?page=datafile-mrankdtl",),
    5: ("https://www.boatrace-tamagawa.com/modules/datafile/",),
    11: ("https://boatrace-biwako.jp/modules/datafile/?page=index_motorrank&start=1",),
    1: ("https://www.kiryu-kyotei.com/sp/index.php?dtl=0&page=datafile-mrankdtl&start=0",),
    6: ("https://www.boatrace-hamanako.jp/modules/datafile/",),
    8: ("https://www.boatrace-tokoname.jp/sp/index.php?page=datafile-motorrank",),
    14: ("https://www.n14.jp/modules/datafile/",),
    18: ("https://www.boatrace-tokuyama.jp/modules/datafile/",),
    21: ("https://www.boatrace-ashiya.com/sp/index.php?page=datafile-motorrank",),
    24: ("https://omurakyotei.jp/data/motor.php",),
    13: (
    "https://boatrace-amagasaki.jp/modules/datafile/",
    "https://www.boatrace-amagasaki.jp/sp/index.php?page=datafile-motorrank",
)}

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

def extract(html):
    parser = VisibleText()
    parser.feed(html)
    text = unicodedata.normalize("NFKC", " ".join(parser.parts))
    matches = re.findall(r"現モーターの使用開始\s*[:：]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    # Marugame labels the motor date separately from its boat date.
    matches += re.findall(r"(?<!現)モーター使用開始\s*[:：]\s*(\d{4})/(\d{1,2})/(\d{1,2})(?!\d)", text)
    dates = {dt.date(*map(int, m)) for m in matches}
    if len(dates) != 1:
        raise ValueError("missing or conflicting motor cycle dates")
    return dates.pop()

def fetch(url):
    req = Request(url, headers={"User-Agent": "MipikaLab motor-cycle research/1.0"})
    with urlopen(req, timeout=20) as response:
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("oversized response")
        charset = response.headers.get_content_charset()
        for encoding in dict.fromkeys([charset, "utf-8", "cp932"]):
            if encoding:
                try:
                    return raw.decode(encoding)
                except UnicodeError:
                    pass
        raise ValueError("unknown character encoding")

def refresh(today, fetcher=fetch):
    """Keep successful independently checked venues; never renew failed checks."""
    cycles={}
    failures={}
    from concurrent.futures import ThreadPoolExecutor
    def check(item):
        venue,urls=item
        try:
            dates={extract(fetcher(url)) for url in urls}
            if len(dates)!=1 or next(iter(dates))>today:
                raise ValueError("conflicting or future cycle date")
            return str(venue),next(iter(dates)).isoformat(),None
        except Exception as exc:
            return str(venue),None,type(exc).__name__
    with ThreadPoolExecutor(max_workers=4) as executor:
        for venue,start,error in executor.map(check,SOURCES.items()):
            if error: failures[venue]=error
            else: cycles[venue]=start
    return cycles,failures

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    cycles, failures = refresh(today)
    if not cycles:
        raise ValueError(f"no verified motor cycles: {failures}")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    temp = a.output.with_suffix(a.output.suffix + ".tmp")
    temp.write_text(json.dumps(cycles, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    temp.replace(a.output)
    print(json.dumps({"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"cycles":cycles,"failures":failures,"sources":SOURCES},ensure_ascii=False))

if __name__ == "__main__":
    main()
