"""Merge validated public-only outputs without erasing confirmed records."""
import json
import sys
from pathlib import Path
from validate_shared_publication import validate

def merge(source, target):
    validate(source)
    for f in sorted(source.glob("*/*.json")):
        dest=target/f.relative_to(source)
        new=json.loads(f.read_text())
        old=json.loads(dest.read_text()) if dest.exists() else ({} if f.name=="meeting-start.json" else [])
        if f.name=="meeting-start.json":
            for venue,m in new.items():
                previous=old.get(venue)
                if previous and any(previous[k]!=m[k] for k in ("date","meeting_title","meeting_day")):
                    raise ValueError("Conflicting meeting identity")
                if previous:
                    racers=previous["racers"].copy()
                    for reg,r in m["racers"].items():
                        if r["starts"]>=racers.get(reg,{}).get("starts",0):
                            racers[reg]=r
                    m=dict(m,racers=racers)
                old[venue]=m
        else:
            index={(r["venue"],r["race"]):r for r in old}
            for r in new:
                key=(r["venue"],r["race"])
                if key in index and index[key]!=r:
                    raise ValueError("Conflicting confirmed result")
                index[key]=r
            old=list(index.values())
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding="utf-8")
        tmp.replace(dest)
    validate(target)

if __name__=="__main__":
    merge(Path(sys.argv[1]),Path(sys.argv[2]))
