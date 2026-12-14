import argparse
from concurrent.futures import ThreadPoolExecutor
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

def cancelled_races(html):
    parser = Rows()
    parser.feed(html)
    cancelled = set()
    for row in parser.rows:
        if not row:
            continue
        match = re.fullmatch(r'(1[0-2]|[1-9])\s*[RＲ]', row[0].strip())
        if match and any(re.sub(r'\s+', '', cell) == 'レース中止' for cell in row[1:]):
            cancelled.add(int(match.group(1)))
    return sorted(cancelled)

def main():
    tz = ZoneInfo("Asia/Tokyo")
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', default=datetime.now(tz).date().isoformat())
    parser.add_argument('--max-age-seconds', type=int, default=0)
    args = parser.parse_args()
    day = date.fromisoformat(args.date)
    output = Path('data/deadlines') / f'{day:%Y%m%d}.json'
    if args.max_age_seconds > 0:
        try:
            cached = json.loads(output.read_text(encoding='utf-8'))
            age = (datetime.now(tz) - datetime.fromisoformat(cached['collected_at'])).total_seconds()
            records = cached['venues']
            if cached['date'] == str(day) and 0 <= age < args.max_age_seconds and set(records) == {str(i) for i in range(1, 25)} and any(v['status'] == 'parsed' for v in records.values()) and not any(v.get('cancellation_check_error') for v in records.values()):
                print(f'Deadline cache hit: {age:.1f}s old', flush=True)
                return
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    print('Deadline cache miss; fetching official schedule', flush=True)
    venues = {}
    started = time.monotonic()
    def collect(venue):
        venue_started = time.monotonic()
        venues = {}
        url = f"https://www.boatrace.jp/owpc/pc/race/racelist?rno=1&jcd={venue:02d}&hd={day:%Y%m%d}"
        try:
            with urlopen(Request(url, headers={"User-Agent": "MipikaLabSchedule/1.0"}), timeout=20) as response:
                html = response.read().decode("utf-8")
            venues[str(venue)] = {"status": "parsed", "races": parse(html)}
        except Exception as error:
            venues[str(venue)] = {"status": "unverified", "races": {}, "error": str(error)}
        # Result list is independent of program availability (including full-day cancellations).
        record = venues[str(venue)]
        try:
            result_url = f"https://www.boatrace.jp/owpc/pc/race/resultlist?hd={day:%Y%m%d}&jcd={venue:02d}"
            with urlopen(Request(result_url, headers={"User-Agent": "MipikaLabSchedule/1.0"}), timeout=20) as response:
                cancelled = cancelled_races(response.read().decode("utf-8"))
            record["cancelled_races"] = cancelled
            for race in cancelled:
                record["races"][str(race)] = None
            if cancelled == list(range(1, 13)):
                record["status"] = "parsed"
                record.pop("error", None)
            print(f"Venue {venue:02d} confirmed cancellations: {cancelled}", flush=True)
        except Exception as error:
            record["cancellation_check_error"] = str(error)
        time.sleep(1)
        print(f'Venue {venue:02d} deadline fetch elapsed={time.monotonic()-venue_started:.1f}s status={record["status"]}', flush=True)
        return str(venue), venues[str(venue)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        venues = dict(pool.map(collect, range(1, 25)))
    output = Path("data/deadlines") / f"{day:%Y%m%d}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps({"date": str(day), "collected_at": datetime.now(tz).isoformat(), "venues": venues}, ensure_ascii=False), encoding="utf-8")
    temp.replace(output)
    print("Parsed venues:", sum(v["status"] == "parsed" for v in venues.values()))
    print(f"Deadline fetch elapsed={time.monotonic()-started:.1f}s; cancellation check errors={sum(bool(v.get('cancellation_check_error')) for v in venues.values())}",flush=True)

if __name__ == "__main__":
    main()
