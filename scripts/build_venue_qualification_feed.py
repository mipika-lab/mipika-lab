"""Build a per-venue feed from verified official standings and meeting rules.
Venue-specific acquisition is deliberately separate.
"""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

JST = timezone(timedelta(hours=9))

def build_venue_feed(snapshot, rules, now):
    venue = snapshot.get("venue")
    day = now.astimezone(JST).date().isoformat()
    if now.tzinfo is None or type(venue) is not int or not 1 <= venue <= 24:
        raise ValueError("invalid venue or time")
    if snapshot.get("date") != day or rules.get("date") != day or rules.get("venue") != venue:
        raise ValueError("date or venue mismatch")
    meeting = snapshot.get("meeting_id")
    if not meeting or rules.get("meeting_id") != meeting:
        raise ValueError("meeting mismatch")
    if snapshot.get("complete") is not True or snapshot.get("official_verified") is not True or rules.get("reviewed") is not True:
        raise ValueError("verification required")
    for source in (snapshot, rules):
        url = urlparse(source.get("source_url", ""))
        if url.scheme != "https" or not url.hostname:
            raise ValueError("missing source")
    if rules.get("phase") != "qualification_active":
        raise ValueError("outside qualification period")
    stamp = datetime.fromisoformat(snapshot["observed_at"])
    if stamp.tzinfo is None or not 0 <= (now-stamp).total_seconds() <= 300:
        raise ValueError("stale snapshot")
    rows = snapshot["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("missing roster")
    ids = set()
    for r in rows:
        reg = r["registration"]
        if type(reg) is not int or not 1000 <= reg <= 9999 or reg in ids or type(r["excluded"]) is not bool or type(r["points"]) is not int or abs(r["points"]) > 1000 or type(r["starts"]) is not int or not 0 <= r["starts"] <= 30:
            raise ValueError("invalid standings")
        ids.add(reg)
    slots = rules["slots"]
    if type(slots) is not int or not 1 <= slots <= sum(not r["excluded"] for r in rows):
        raise ValueError("invalid slots")
    tables = rules.get("remaining_score_tables", {})
    if not isinstance(tables, dict) or not set(tables) <= {str(i) for i in ids}:
        raise ValueError("invalid scoring roster")
    for ts in tables.values():
        if not isinstance(ts, list) or len(ts) > 4 or any(not isinstance(t,list) or len(t)!=6 or any(type(p) is not int or not 0<=p<=99 for p in t) or t!=sorted(t,reverse=True) for t in ts):
            raise ValueError("invalid score table")
    complete_schedule = rules.get("remaining_schedule_verified") is True and all(str(r["registration"]) in tables for r in rows if not r["excluded"])
    return dict(schema_version=1,date=day,venue=venue,meeting_id=meeting,source="official_standings",complete=True,rules_verified=True,observed_at=stamp.isoformat(),slots=slots,rows=rows,remaining_score_tables=tables,qualification_final_day=rules.get("qualification_final_day") is True,remaining_schedule_verified=complete_schedule,tie_rules_verified=rules.get("tie_rules_verified") is True,standings_source_url=snapshot["source_url"],rules_source_url=rules["source_url"])
