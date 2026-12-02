"""Fetch official current motor cycle dates. Amagasaki pilot; no historical inference."""
import argparse
import datetime as dt
import json
import re
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = {13: (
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
    for venue,urls in SOURCES.items():
        try:
            dates={extract(fetcher(url)) for url in urls}
            if len(dates)!=1 or next(iter(dates))>today:
                raise ValueError("conflicting or future cycle date")
            cycles[str(venue)]=next(iter(dates)).isoformat()
        except Exception as exc:
            failures[str(venue)]=type(exc).__name__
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
    print(json.dumps({"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"cycles":cycles,"sources":SOURCES},ensure_ascii=False))

if __name__ == "__main__":
    main()
