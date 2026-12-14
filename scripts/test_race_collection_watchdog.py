import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from race_collection_watchdog import stale,busy,JST,recovery_target
now=dt.datetime(2026,12,14,13,45,tzinfo=JST)
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    assert stale(now,root)
    f=root/"20261214.json"
    for minutes,expected in [(5,False),(9,False),(10,True),(20,True)]:
        f.write_text(json.dumps({"date":"2026-12-14","observed_at":(now-dt.timedelta(minutes=minutes)).isoformat()}))
        assert stale(now,root)==expected
    assert not stale(now.replace(hour=23,minute=30),root)
    assert not stale(now.replace(hour=6),root)
run={"event":"schedule","head_branch":"main","status":"in_progress","created_at":(now-dt.timedelta(minutes=30)).isoformat()}
assert busy([run],now)
assert not busy([{**run,"event":"push"}],now)
assert not busy([{**run,"status":"completed"}],now)
assert busy([{**run,"status":"completed","created_at":(now-dt.timedelta(minutes=4)).isoformat()}],now)
print("PASS stale collection recovery, window and duplicate guards")

assert recovery_target(True)==("unified-race-operations.yml",{"mode":"live","scope":"live_races","watchdog":"true"})
assert recovery_target(False)==("race-conditions.yml",{"watchdog":"true"})
