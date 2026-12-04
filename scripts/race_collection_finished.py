"""Conservative stop condition for automatic exhibition collection (JST)."""
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")

def finished(now, schedule, program_races, coverage):
    day = now.date().isoformat()
    if schedule.get("date") != day or coverage.get("date") != day:
        return False
    for stamp in (schedule.get("collected_at"), coverage.get("observed_at")):
        age = (now - datetime.fromisoformat(stamp)).total_seconds()
        if not 0 <= age <= 600:
            return False
    venues = schedule["venues"]
    if set(venues) != {str(i) for i in range(1, 25)}:
        return False
    active = {v for v, r in venues.items() if r["status"] == "parsed"}
    # Any unexpected venue error or missing program venue is unsafe to stop on.
    if any(r.get("cancellation_check_error") or
           (r["status"] != "parsed" and r.get("error") != "Deadline row not recognized")
           for r in venues.values()):
        return False
    if not active or active != set(program_races):
        return False
    deadlines = []
    for v in active:
        record = venues[v]
        races = record["races"]
        cancelled = {str(i) for i in record.get("cancelled_races", [])}
        if set(races) != {str(i) for i in range(1, 13)}:
            return False
        if program_races[v] != set(races):
            return False
        cv = coverage["venues"][v]
        if cv["schedule_status"] != "parsed" or cv["pending"] != 0:
            return False
        if set(cv["races"]) != set(races):
            return False
        for race, time in races.items():
            if race in cancelled:
                continue
            if not isinstance(time, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time):
                return False
            deadlines.append(datetime.fromisoformat(day + "T" + time).replace(tzinfo=JST))
    return bool(deadlines) and now >= max(deadlines) + timedelta(minutes=10)

def main():
    now = datetime.now(JST)
    key = now.strftime("%Y%m%d")
    try:
        programs = {}
        for p in Path("data/programs", key).glob("??-??.json"):
            v, r = p.stem.split("-")
            programs.setdefault(str(int(v)), set()).add(str(int(r)))
        schedule = json.loads(Path("data/deadlines", key + ".json").read_text())
        coverage = json.loads(Path("data/exhibition-coverage", key + ".json").read_text())
        result = finished(now, schedule, programs, coverage)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        result = False
    print("true" if result else "false")

if __name__ == "__main__":
    main()
