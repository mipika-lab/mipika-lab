"""Offline integration checks: official saved cards remain unchanged."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from accumulate_fl_incidents import accumulate
from preview_fl_rest import preview
from apply_start_penalty_evidence import apply

def main():
    day="2026-12-03"
    root=Path("data/start-penalties/20261203")
    cards=list(root.glob("??-??.json"))
    assert cards, "saved official cards missing"
    regs=set()
    for p in cards:
        d=json.loads(p.read_text())
        assert d["date"]==day
        assert len(d["entries"])==6
        for reg,counts in d["entries"].items():
            assert reg.isdigit() and len(reg)==4
            assert all(isinstance(counts[k]["current"],int) and counts[k]["current"]>=0 for k in ("F","L"))
            regs.add(reg)
    before={p:p.read_bytes() for p in cards}
    with TemporaryDirectory() as tmp:
        apply(root.parent,day,{"date":day,"entries":{}},Path(tmp))
        for p in cards:
            assert json.loads(p.read_text())==json.loads((Path(tmp)/root.name/p.name).read_text())
            assert p.read_bytes()==before[p]
    entries=[dict(lane=i,registration=str(5000+i),start_status="normal",finish_status="01") for i in range(1,7)]
    entries[0].update(start_status="F",finish_status="F")
    entries[1].update(start_status="L",finish_status="L0")
    rec=dict(date=day,venue=13,race=1,entries=entries)
    ledger=accumulate({},[rec,rec],day)
    assert len(ledger["incidents"])==2
    i=next(x for x in ledger["incidents"].values() if x["kind"]=="F")
    i["verified_rest"]=dict(start="2026-12-04",end="2027-01-02",verified_as_of=day,official=True,source_url="https://example.org/fixture")
    assert preview(ledger,day)["entries"]["5001"]["F"]["pending_known"]==1
    assert preview(ledger,"2027-01-03")["entries"]["5001"]["F"]["unknown"]==1
    i["verified_rest"].update(completion_confirmed=True,verified_as_of="2027-01-03")
    assert preview(ledger,"2027-01-03")["entries"]["5001"]["F"]["served_known"]==1
    print(f"Offline integration passed: {len(cards)} saved cards, {len(regs)} unique racers; no production writes")
if __name__=="__main__":
    main()
