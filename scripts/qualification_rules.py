"""Validate manually transcribed meeting rules before using them in a feed.
This does not extract PDF text or establish that a source has been reviewed.
"""
from urllib.parse import urlparse
from datetime import date

def validate_rules(rules, meeting_id, day):
    if rules.get("meeting_id")!=meeting_id or rules.get("venue")!=13:
        raise ValueError("meeting mismatch")
    if rules.get("reviewed") is not True:
        raise ValueError("review required")
    url=urlparse(rules.get("source_url",""))
    if url.scheme!="https" or url.hostname not in ("boatrace-amagasaki.jp","www.boatrace-amagasaki.jp") or not url.path.lower().endswith(".pdf"):
        raise ValueError("official PDF source required")
    start=date.fromisoformat(rules["qualification_start"])
    end=date.fromisoformat(rules["qualification_end"])
    if not start<=date.fromisoformat(day)<=end:
        raise ValueError("outside qualification period")
    slots=rules.get("slots")
    if type(slots) is not int or not 1<=slots<=48:
        raise ValueError("invalid slots")
    tables=rules.get("score_tables")
    if not isinstance(tables,dict) or not tables:
        raise ValueError("missing score tables")
    for label, table in tables.items():
        if not isinstance(label,str) or not label.strip() or not isinstance(table,list) or len(table)!=6 or any(type(n) is not int or not 0<=n<=99 for n in table) or any(a<b for a,b in zip(table,table[1:])):
            raise ValueError("invalid score table")
    return slots,tables

def scores_for_remaining(rules, meeting_id, day, race_types):
    slots,tables=validate_rules(rules,meeting_id,day)
    if not isinstance(race_types,list) or len(race_types)>4 or any(not isinstance(t,str) or t not in tables for t in race_types):
        raise ValueError("unverified race type")
    return slots,[list(tables[t]) for t in race_types]
