"""Adapt fresh verified live race deadlines to the exhibition planner schema."""
import datetime as dt
import json
from pathlib import Path

JST=dt.timezone(dt.timedelta(hours=9))

def adapt(data,now):
    checked=dt.datetime.fromisoformat(data["checked_at"])
    if checked.tzinfo is None or data["date"]!=now.astimezone(JST).date().isoformat():
        raise ValueError("Live deadline date mismatch")
    if not 0<=(now-checked).total_seconds()<=300:
        raise ValueError("Live deadline snapshot too old")
    venues={}
    for key,venue in data["venues"].items():
        if venue.get("status")!="confirmed" or venue.get("change_notice"):
            continue
        times=venue.get("deadlines",{})
        if set(times)!=set(str(i) for i in range(1,13)):
            continue
        if not all(isinstance(v,str) and len(v)==5 for v in times.values()):
            continue
        # Complete verified 12-race deadline table; no cancelled race is inferred.
        venues[key]=dict(status="parsed",cancellation_check_error=False,
                         cancelled_races=[],races=times)
    return dict(date=data["date"],collected_at=data["checked_at"],venues=venues)

def main():
    source=Path(".local/live-deadlines.json")
    output=Path(".local/ai-deadlines.json")
    data=adapt(json.loads(source.read_text()),dt.datetime.now(dt.timezone.utc))
    if not data["venues"]:raise ValueError("No eligible verified deadline venues")
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print("Verified venues:",len(data["venues"]))

if __name__=="__main__":main()
