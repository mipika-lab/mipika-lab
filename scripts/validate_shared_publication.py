"""Validate staged public results before any production publication."""
import json
import re
import sys
from pathlib import Path

def validate(root):
    files=list(root.rglob("*.json"))
    if not files:
        raise ValueError("No public output")
    for f in files:
        if f.name not in ("meeting-start.json","official-results.json"):
            raise ValueError(f"Unexpected public file: {f}")
        day=f.parent.name
        if not re.fullmatch(r"\d{8}",day):
            raise ValueError(f"Invalid date directory: {f}")
        date=f"{day[:4]}-{day[4:6]}-{day[6:]}"
        data=json.loads(f.read_text(encoding="utf-8"))
        if f.name=="meeting-start.json":
            for venue,m in data.items():
                assert set(m)=={"date","venue","meeting_day","meeting_title","racers"}
                assert m["date"]==date and str(m["venue"])==venue
                assert 1<=int(venue)<=24 and m["meeting_day"]>=1 and m["meeting_title"]
                for reg,r in m["racers"].items():
                    assert set(r)=={"starts","average_st"}
                    assert reg.isdigit() and r["starts"]>0 and 0<=r["average_st"]<=1
        else:
            seen=set()
            for r in data:
                assert set(r)=={"date","venue","race","combination"}
                assert r["date"]==date and 1<=int(r["venue"])<=24 and 1<=int(r["race"])<=12
                assert re.fullmatch(r"[1-6]-[1-6]-[1-6]",r["combination"])
                assert len(set(r["combination"].split("-")))==3
                key=(r["venue"],r["race"])
                assert key not in seen
                seen.add(key)
    print("Validated public files:",len(files))

if __name__=="__main__":
    validate(Path(sys.argv[1]))
