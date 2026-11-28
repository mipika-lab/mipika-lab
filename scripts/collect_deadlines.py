import argparse
import json
import re
import time
from datetime import datetime, date
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request, urlopen
from html.parser import HTMLParser

class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None
    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

def parse(html):
    parser = Rows()
    parser.feed(html)
    for row in parser.rows:
        if not row or "締切予定時刻" not in row[0]:
            continue
        values = row[1:]
        if len(values) != 12:
            continue
        if not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v) or v in ("", "-", "—", "中止") for v in values):
            continue
        return {str(i): v if re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v) else None for i, v in enumerate(values, 1)}
    raise ValueError("Deadline row not recognized")

def main():
    tz = ZoneInfo("Asia/Tokyo")
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', default=datetime.now(tz).date().isoformat())
    day = date.fromisoformat(parser.parse_args().date)
    venues = {}
    for venue in range(1, 25):
        url = f"https://www.boatrace.jp/owpc/pc/race/racelist?rno=1&jcd={venue:02d}&hd={day:%Y%m%d}"
        try:
            with urlopen(Request(url, headers={"User-Agent": "MipikaLabSchedule/1.0"}), timeout=20) as response:
                html = response.read().decode("utf-8")
            venues[str(venue)] = {"status": "parsed", "races": parse(html)}
        except Exception as error:
            venues[str(venue)] = {"status": "unverified", "races": {}, "error": str(error)}
        time.sleep(1)
    output = Path("data/deadlines") / f"{day:%Y%m%d}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps({"date": str(day), "collected_at": datetime.now(tz).isoformat(), "venues": venues}, ensure_ascii=False), encoding="utf-8")
    temp.replace(output)
    print("Parsed venues:", sum(v["status"] == "parsed" for v in venues.values()))

if __name__ == "__main__":
    main()
