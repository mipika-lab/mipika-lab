"""Meeting ST statistics from confirmed results and explicit verified meeting boundaries."""
import datetime as dt
import math
from collections import defaultdict

def meeting_st(results, venue, start, day, race):
    if not isinstance(start, dt.date) or start > day:
        raise ValueError("invalid meeting start")
    samples = defaultdict(list)
    seen = set()
    for date, record in results:
        if record["venue"] != venue or not start <= date <= day:
            continue
        if date == day and record["race"] >= race:
            continue
        key = (date, record["race"])
        if key in seen:
            raise ValueError("duplicate meeting result")
        seen.add(key)
        entries = record["entries"]
        if sorted(e["lane"] for e in entries) != list(range(1, 7)):
            raise ValueError("incomplete result")
        valid = [e for e in entries if e.get("start_status") == "normal"
                 and type(e.get("st")) in (int, float)
                 and math.isfinite(e["st"]) and e["st"] >= 0]
        for e in valid:
            rank = 1 + sum(other["st"] < e["st"] for other in valid)
            samples[str(e["registration"])].append((e["st"], rank))
    return {reg: {"average_st": round(sum(s for s, _ in rows)/len(rows), 3),
                  "average_rank": round(sum(r for _, r in rows)/len(rows), 2),
                  "samples": len(rows)}
            for reg, rows in samples.items()}

def verified_meeting_start(results, venue, day, race, number):
    """Conservative check: missing or cancelled races need explicit review."""
    if type(number) is not int or not 1 <= number <= 15:
        return None
    start = day - dt.timedelta(days=number - 1)
    for offset in range(number):
        date = start + dt.timedelta(days=offset)
        expected = set(range(1, race if date == day else 13))
        records = [r for rd, r in results if rd == date and r["venue"] == venue
                   and (date != day or r["race"] < race)]
        if len(records) != len(expected) or {r["race"] for r in records} != expected:
            return None
        if any(r.get("meeting_day") != offset + 1 for r in records):
            return None
    return start

def reviewed_meeting_days(results, venue, day, race, number, calendar):
    """Accept postponements only with explicit verified calendar, never infer across gaps.
    calendar maps each actual racing date to its official meeting day number.
    """
    if type(number) is not int or not 1 <= number <= 15 or calendar.get(day) != number:
        return None
    dates = sorted(calendar)
    if not dates or dates[-1] != day or [calendar[d] for d in dates] != list(range(1, number+1)):
        return None
    selected = []
    for date in dates:
        expected = set(range(1, race if date == day else 13))
        rows = [(rd,r) for rd,r in results if rd == date and r["venue"] == venue
                and (date != day or r["race"] < race)]
        if len(rows) != len(expected) or {r["race"] for _,r in rows} != expected:
            return None
        if any(r.get("meeting_day") != calendar[date] for _,r in rows):
            return None
        selected.extend(rows)
    return dates[0], selected

def observed_meeting_prefix(results, venue, day, race, number):
    """Use explicit archive meeting-day labels, allowing postponed calendar days.
    Reject ambiguous days, missing completed races, and contradictory labels.
    Return prior completed days plus a contiguous prefix of today's results.
    """
    if type(number) is not int or not 1 <= number <= 15:
        return None
    by_date=defaultdict(list)
    for rd,r in results:
        if r["venue"]==venue and day-dt.timedelta(days=30)<=rd<=day and (rd!=day or r["race"]<race):
            by_date[rd].append(r)
    selected=[]
    cursor=day
    for expected in range(number-1,0,-1):
        earlier=[d for d in by_date if d<cursor]
        if not earlier:
            return None
        cursor=max(earlier)
        rows=by_date[cursor]
        if len(rows)!=12 or {r["race"] for r in rows}!=set(range(1,13)) or any(r.get("meeting_day")!=expected for r in rows):
            return None
        selected.extend((cursor,r) for r in rows)
    today=by_date.get(day,[])
    if any(r.get("meeting_day")!=number for r in today) or len({r["race"] for r in today})!=len(today):
        return None
    prefix=[]
    lookup={r["race"]:r for r in today}
    for n in range(1,race):
        if n not in lookup: break
        prefix.append((day,lookup[n]))
    if len(prefix)!=len(today):
        return None
    scope="before_target_race" if len(prefix)==race-1 else "through_previous_day" if not prefix else "through_confirmed_prefix"
    return min([day]+[d for d,_ in selected]),selected+prefix,scope
