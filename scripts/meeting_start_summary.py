"""Aggregate actual normal starts from verified race records."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
import datetime as dt
import unittest

def summarize(records, venue, date, meeting_day, meeting_title):
    if not meeting_title or not isinstance(meeting_day, int) or meeting_day < 1:
        raise ValueError("Meeting identity required")
    target = dt.date.fromisoformat(date)
    # Walk backwards through observed meeting days, stopping at any
    # conflicting meeting or repeated day-one boundary. Missing days
    # are not guessed; postponed calendar days may be skipped.
    dates = defaultdict(set)
    for race in records:
        if race.get("venue") == venue:
            observed = dt.date.fromisoformat(race["date"])
            if 0 <= (target-observed).days <= 21:
                dates[observed].add((race.get("meeting_title"), race.get("meeting_day")))
    allowed = {target}
    expected = meeting_day - 1
    for observed in sorted((d for d in dates if d < target), reverse=True):
        if expected < 1 or dates[observed] != {(meeting_title, expected)}:
            break
        allowed.add(observed)
        expected -= 1
    totals = defaultdict(list)
    seen = set()
    for race in records:
        if race.get("venue") != venue or race.get("meeting_title") != meeting_title:
            continue
        day = race.get("meeting_day")
        if not isinstance(day, int) or not 1 <= day <= meeting_day:
            continue
        if dt.date.fromisoformat(race["date"]) not in allowed:
            continue
        elapsed = (target - dt.date.fromisoformat(race["date"])).days
        if not 0 <= elapsed <= 21 or elapsed < meeting_day - day:
            continue
        key = (race["date"], venue, race["race"])
        if key in seen:
            continue
        seen.add(key)
        if race.get("trifecta", {}).get("status") == "not_established":
            continue
        for entry in race["entries"]:
            st = entry.get("st")
            if entry.get("start_status") == "normal" and isinstance(st, (int, float)) and 0 <= st <= 1:
                totals[entry["registration"]].append(Decimal(str(st)))
    return {reg: {"starts": len(values), "average_st": float((sum(values)/len(values)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))}
            for reg, values in sorted(totals.items())}

class Tests(unittest.TestCase):
    def test_normal_st_and_duplicate(self):
        r = dict(venue=1,date="2026-12-05",meeting_day=1,meeting_title="test",race=1,entries=[
            dict(registration="5264",st=.15,start_status="normal"),
            dict(registration="1234",st=None,start_status="F")])
        self.assertEqual(summarize([r,r],1,"2026-12-05",1,"test"),{"5264":{"starts":1,"average_st":.15}})
    def test_repeated_title_day_one(self):
        old = dict(venue=1,date="2026-12-04",meeting_day=1,meeting_title="test",race=1,entries=[
            dict(registration="5264",st=.30,start_status="normal")])
        new = dict(old,date="2026-12-05",entries=[dict(registration="5264",st=.10,start_status="normal")])
        self.assertEqual(summarize([old,new],1,"2026-12-05",1,"test"),{"5264":{"starts":1,"average_st":.10}})
    def test_other_meeting(self):
        r = dict(venue=1,date="2026-12-04",meeting_day=1,meeting_title="old",race=1,entries=[])
        self.assertEqual(summarize([r],1,"2026-12-05",1,"new"),{})

if __name__ == "__main__":
    unittest.main()
