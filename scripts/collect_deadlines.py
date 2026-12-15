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

def collect_all(day, opener=None, pause=None, selected=None):
    """Balance independent requests across a single six-worker pool.

    Full scans fetch all 24; selective refreshes use verified active venues.
    No request timeout is shortened. Keep the original aggregate pause budget (one second per venue).
    """
    opener = urlopen if opener is None else opener
    pause = time.sleep if pause is None else pause
    def collect(task):
        venue,kind=task
        started=time.monotonic()
        headers={"User-Agent":"MipikaLabSchedule/1.0"}
        try:
            if kind=="schedule":
                url=f"https://www.boatrace.jp/owpc/pc/race/racelist?rno=1&jcd={venue:02d}&hd={day:%Y%m%d}"
                with opener(Request(url,headers=headers), timeout=20) as response:
                    record={"status":"parsed","races":parse(response.read().decode("utf-8"))}
            else:
                url=f"https://www.boatrace.jp/owpc/pc/race/resultlist?hd={day:%Y%m%d}&jcd={venue:02d}"
                with opener(Request(url,headers=headers), timeout=20) as response:
                    record={"cancelled_races":cancelled_races(response.read().decode("utf-8"))}
        except Exception as error:
            record={"status":"unverified","races":{},"error":str(error)} if kind=="schedule" else {"cancellation_check_error":str(error)}
        finally:
            pause(0.5)
        print(f"Venue {venue:02d} {kind} fetch elapsed={time.monotonic()-started:.1f}s",flush=True)
        return venue,kind,record
    selected=list(range(1, 25)) if selected is None else sorted(selected)
    tasks=[(venue,kind) for venue in selected for kind in ("schedule","cancellation")]
    with ThreadPoolExecutor(max_workers=6) as pool:
        parts={(venue,kind):record for venue,kind,record in pool.map(collect,tasks)}
    venues={}
    for venue in selected:
        record=parts[venue,"schedule"]
        record.update(parts[venue,"cancellation"])
        cancelled=record.get("cancelled_races",[])
        for race in cancelled:record["races"][str(race)]=None
        if cancelled==list(range(1,13)):
            record["status"]="parsed"
            record.pop("error",None)
        venues[str(venue)]=record
    return venues

def selective_venues(cached,day,now,program_dir):
    """Use selective refresh only after a recent full scan agrees with all program cards."""
    try:
        if cached["date"]!=str(day):return None
        full=datetime.fromisoformat(cached["full_scan_at"])
        if not 0<=(now-full).total_seconds()<1800:return None
        records=cached["venues"]
        if set(records)!={str(i) for i in range(1,25)}:return None
        if any(v.get("cancellation_check_error") for v in records.values()):return None
        active={int(k) for k,v in records.items() if v["status"]=="parsed"}
        if not active:return None
        for k,v in records.items():
            if int(k) not in active and (v.get("status")!="unverified" or v.get("error")!="Deadline row not recognized" or v.get("races") or v.get("cancelled_races")):return None
        expected={f"{v:02}-{n:02}.json" for v in active for n in range(1,13)}
        if {p.name for p in program_dir.glob("??-??.json")}!=expected:return None
        return active
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return None

def main():
    tz = ZoneInfo("Asia/Tokyo")
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', default=datetime.now(tz).date().isoformat())
    parser.add_argument('--max-age-seconds', type=int, default=0)
    args = parser.parse_args()
    day = date.fromisoformat(args.date)
    output = Path('data/deadlines') / f'{day:%Y%m%d}.json'
    cached={}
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
    now=datetime.now(tz)
    selected=selective_venues(cached,day,now,Path("data/programs")/f"{day:%Y%m%d}") if args.max_age_seconds>0 else None
    if selected is None:
        venues=collect_all(day)
        full_scan_at=now.isoformat()
    else:
        refreshed=collect_all(day,selected=selected)
        venues={**cached["venues"],**refreshed}
        full_scan_at=cached["full_scan_at"]
        # A partial refresh cannot certify a fresh full scan; force the next
        # cycle to rediscover all venues if any active schedule is unverified.
        if any(v.get("status")!="parsed" or v.get("cancellation_check_error") for v in refreshed.values()):
            full_scan_at=""
        print(f"Selective deadline refresh: {len(selected)} of 24 venues",flush=True)
    output = Path("data/deadlines") / f"{day:%Y%m%d}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps({"date": str(day), "collected_at": datetime.now(tz).isoformat(), "full_scan_at":full_scan_at, "venues": venues}, ensure_ascii=False), encoding="utf-8")
    temp.replace(output)
    print("Parsed venues:", sum(v["status"] == "parsed" for v in venues.values()))
    print(f"Deadline fetch elapsed={time.monotonic()-started:.1f}s; cancellation check errors={sum(bool(v.get('cancellation_check_error')) for v in venues.values())}",flush=True)

if __name__ == "__main__":
    main()
