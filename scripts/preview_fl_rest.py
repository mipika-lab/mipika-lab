"""Preview only: derive confirmed rest status from dated official evidence.
An incident ledger is not proof that all earlier incidents are known.
"""
import argparse
import json
from datetime import date
from pathlib import Path

def status(incident, target):
    day = date.fromisoformat(target)
    happened = date.fromisoformat(incident["date"])
    if happened > day:
        return "future"
    rest = incident.get("verified_rest")
    if not isinstance(rest, dict) or rest.get("official") is not True:
        return "unknown"
    if not str(rest.get("source_url", "")).startswith("https://"):
        return "unknown"
    try:
        start, end, checked = (date.fromisoformat(rest[k]) for k in ("start", "end", "verified_as_of"))
    except (KeyError, TypeError, ValueError):
        return "unknown"
    if not happened < start <= end or not happened <= checked <= day:
        return "unknown"
    # A scheduled end date alone is not proof of actual completion.
    if day > end:
        return "served" if rest.get("completion_confirmed") is True and checked > end else "unknown"
    return "pending"

def preview(ledger, target):
    result = {}
    for key, incident in ledger.get("incidents", {}).items():
        state = status(incident, target)
        if state == "future":
            continue
        reg = incident["registration"]
        row = result.setdefault(reg, {"F": {"pending_known": 0, "served_known": 0, "unknown": 0}, "L": {"pending_known": 0, "served_known": 0, "unknown": 0}})
        field = {"pending": "pending_known", "served": "served_known", "unknown": "unknown"}[state]
        row[incident["kind"]][field] += 1
    return {"date": target, "publication_ready": False, "entries": result}

def self_test():
    i = {"date":"2026-10-20","registration":"1234","kind":"F"}
    assert status(i,"2026-10-19")=="future"
    assert status(i,"2026-12-03")=="unknown"
    i["verified_rest"]={"start":"2026-12-04","end":"2027-01-02","verified_as_of":"2026-12-03","official":True,"source_url":"https://example.org/fixture"}
    assert status(i,"2026-12-03")=="pending"
    assert status(i,"2027-01-02")=="pending"
    assert status(i,"2027-01-03")=="unknown"
    i["verified_rest"].update(completion_confirmed=True,verified_as_of="2027-01-03")
    assert status(i,"2027-01-03")=="served"
    assert status(i,"2026-12-03")=="unknown"
    assert not preview({"incidents":{"a":i}},"2027-01-03")["publication_ready"]
    print("8 rest preview checks passed")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--ledger",type=Path)
    p.add_argument("--date")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.self_test:
        self_test()
    else:
        if not all((a.ledger,a.date,a.output)):
            p.error("ledger, date, output required")
        result=preview(json.loads(a.ledger.read_text()),a.date)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
