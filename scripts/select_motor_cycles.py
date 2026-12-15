"""Retain reviewed motor cycles and detect a full-fleet reset from complete programs."""
import datetime as dt
import json
from pathlib import Path

def select(target, snapshot, as_of):
    if target < as_of:return {}
    return {str(int(v)): start for v,start in snapshot.items()
            if 1 <= int(v) <= 24 and dt.date.fromisoformat(start) <= target}

def select_latest(target, config, extra=None):
    selected={}
    paths=list(config.glob("motor-cycles-reviewed-*.json"))
    if extra is not None:
        paths.extend(extra.glob("motor-cycles-reviewed-*.json"))
    for path in sorted(paths,key=lambda p:p.name):
        as_of=dt.datetime.strptime(path.stem.rsplit("-",1)[-1],"%Y%m%d").date()
        for venue,start in select(target,json.loads(path.read_text()),as_of).items():
            selected[venue]=max(selected.get(venue,start),start)
    return selected

def fleet(cards,venue,day):
    """A complete 12-race fleet with consistent motor rates, never a partial archive."""
    cards=[c for c in cards if c.get("venue")==venue]
    if len(cards)!=12 or {c.get("race") for c in cards}!=set(range(1,13)):return None
    if any(c.get("date")!=day.isoformat() or len(c.get("entries",[]))!=6 for c in cards):return None
    rates={}
    for card in cards:
        entries=card["entries"]
        if {e.get("lane") for e in entries}!=set(range(1,7)):return None
        for e in entries:
            motor,rate=e.get("motor_number"),e.get("motor_top2")
            if type(motor)!=int or motor<=0 or type(rate) not in (int,float) or not 0<=rate<=100:return None
            if motor in rates and rates[motor]!=rate:return None
            rates[motor]=rate
    return rates if len(rates)>=35 else None

def detect(day,cards,cycles,archive):
    """A complete opening-day zero fleet after a complete prior nonzero meeting."""
    changed={}
    for venue,start in cycles.items():
        if start>=day:continue
        current=[c for c in cards if c.get("venue")==venue]
        if not current or any(c.get("meeting_day")!=1 for c in current):continue
        rates=fleet(current,venue,day)
        if rates is None or any(rates.values()):continue
        # Use the most recent saved meeting day, not an arbitrarily old positive fleet.
        for offset in range(1,61):
            before=day-dt.timedelta(days=offset)
            if before<start:break
            files=sorted((archive/before.strftime("%Y%m%d")).glob(f"{venue:02}-??.json"))
            if not files:continue
            try:previous=[json.loads(p.read_text()) for p in files]
            except (OSError,ValueError):break
            old=fleet(previous,venue,before)
            if old is not None and sum(rate>0 for rate in old.values())>=30:
                changed[venue]=day
            break
    return changed

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("target",type=dt.date.fromisoformat)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--extra-snapshots",type=Path)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    result=select_latest(a.target,root/"config",a.extra_snapshots)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result)+"\n")
    print("Selected cycle dates:",len(result))
