"""Build dated F/L evidence from explicitly verified, complete per-racer snapshots.
No inference from missing rows; future rest dates require a fresh verified snapshot.
"""
import argparse
import json
from datetime import date
from pathlib import Path

def build(ledger, target):
    date.fromisoformat(target)
    result = {}
    for reg, row in ledger.get("entries", {}).items():
        if not reg.isdigit() or row.get("verified_as_of") != target or row.get("complete") is not True:
            continue
        incidents = []
        seen = set()
        for item in row.get("incidents", []):
            ident = item.get("id")
            kind = item.get("kind")
            source = item.get("source_url", "")
            status = item.get("status")
            if not ident or ident in seen or kind not in ("F", "L") or not source.startswith("https://") or status not in ("served", "pending"):
                break
            seen.add(ident)
            incidents.append(dict(id=ident, kind=kind, source_url=source, status=status))
        else:
            result[reg] = dict(complete=True, as_of=target, incidents=incidents)
    return dict(date=target, entries=result)

def self_test():
    day = "2026-12-03"
    row = dict(complete=True, verified_as_of=day, incidents=[dict(id="a", kind="F", source_url="https://example.org", status="pending")])
    ledger = dict(entries={"1234":row, "9999":dict(row, complete=False)})
    assert set(build(ledger,day)["entries"]) == {"1234"}
    assert not build(ledger,"2026-12-04")["entries"]
    assert not build(dict(entries={"1234":dict(row, incidents=row["incidents"]*2)}),day)["entries"]
    carry=dict(entries={"1234":dict(row,incidents=[
        dict(id="prior-term",kind="F",source_url="https://example.org/old",status="pending"),
        dict(id="current-term",kind="F",source_url="https://example.org/new",status="served")])})
    from start_penalty_evidence import pending_counts
    assert pending_counts("1234",day,build(carry,day)["entries"])=={"F":1,"L":0}
    assert pending_counts("1234","2026-12-04",build(carry,"2026-12-04")["entries"])=={"F":None,"L":None}
    print("Verified ledger adapter checks passed")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--date")
    p.add_argument("--ledger", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.self_test:
        self_test()
    else:
        if not all((a.date,a.ledger,a.output)):
            p.error("date, ledger and output required")
        data = build(json.loads(a.ledger.read_text()),a.date)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        print("Verified racer records:",len(data["entries"]))
