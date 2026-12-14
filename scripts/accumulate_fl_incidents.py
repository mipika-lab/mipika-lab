"""Accumulate official result incidents without inferring suspension dates.
L0 is racer-attributable; L1 is excluded from the penalty ledger.
Unclassified L incidents remain outside the penalty ledger.
"""
import argparse
import json
from datetime import date
from pathlib import Path

def accumulate(ledger, records, baseline):
    entries = ledger.setdefault("incidents", {})
    for record in records:
        day = record["date"]
        date.fromisoformat(day)
        if day < baseline:
            continue
        v, r = record["venue"], record["race"]
        if not 1 <= v <= 24 or not 1 <= r <= 12:
            raise ValueError("invalid race")
        racers = record["entries"]
        if sorted(e["lane"] for e in racers) != list(range(1, 7)):
            continue
        for e in racers:
            kind, status = e.get("start_status"), e.get("finish_status")
            if kind != "F" and not (kind == "L" and status == "L0"):
                continue
            reg = str(e["registration"])
            if len(reg) != 4 or not reg.isdigit():
                raise ValueError("invalid registration")
            key = f"{day}/{v:02}/{r:02}/{reg}/{kind}"
            row = dict(registration=reg, date=day, venue=v, race=r, lane=e["lane"], kind=kind,
                       source_url=f"https://www.boatrace.jp/owpc/pc/race/raceresult?hd={day.replace('-','')}&jcd={v:02}&rno={r}")
            if key in entries:
                if any(entries[key].get(k) != value for k, value in row.items()):
                    raise ValueError("incident conflict: "+key)
            else:
                entries[key] = dict(row, rest_start=None, rest_end=None, rest_status="unknown")
    return ledger

def self_test():
    day="2026-12-03"
    entries=[dict(lane=i,registration=str(5000+i),start_status="normal",finish_status="01") for i in range(1,7)]
    entries[0].update(start_status="F",finish_status="F")
    entries[1].update(start_status="L",finish_status="L0")
    entries[2].update(start_status="L",finish_status="L1")
    record=dict(date=day,venue=13,race=1,entries=entries)
    ledger=accumulate({},[record,record],day)
    assert len(ledger["incidents"])==2
    assert all(x["rest_status"]=="unknown" for x in ledger["incidents"].values())
    assert not accumulate({},[record],"2026-12-04")["incidents"]
    assert not accumulate({},[dict(record,entries=entries[:5])],day)["incidents"]
    print("F/L incident accumulation checks passed")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--ledger",type=Path,required=False)
    p.add_argument("--baseline",default="2026-12-03")
    p.add_argument("--day",help="Restrict incident ledger to this official result date")
    a=p.parse_args()
    if a.self_test:
        self_test()
    else:
        if not a.ledger:
            p.error("--ledger required")
        date.fromisoformat(a.baseline)
        ledger=json.loads(a.ledger.read_text()) if a.ledger.exists() else dict(schema_version=1,baseline=a.baseline,incidents={})
        if ledger.get("baseline")!=a.baseline:
            raise ValueError("baseline mismatch")
        records=[json.loads(f.read_text()) for f in sorted(a.results.glob("????????/??-??.json"))]
        if a.day:
            date.fromisoformat(a.day)
            if ledger.get("date",a.day)!=a.day: raise ValueError("ledger date mismatch")
            ledger["date"]=a.day
            records=[r for r in records if r["date"]==a.day]
        accumulate(ledger,records,a.baseline)
        a.ledger.parent.mkdir(parents=True,exist_ok=True)
        tmp=a.ledger.with_suffix(".tmp")
        tmp.write_text(json.dumps(ledger,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
        tmp.replace(a.ledger)
        print("Result cards:",len(records),"Recorded incidents:",len(ledger["incidents"]))
