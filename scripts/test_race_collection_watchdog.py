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
    for minutes,expected in [(4,False),(5,True),(9,True),(10,True),(20,True)]:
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

from race_collection_watchdog import live_jobs
active={**run,"display_title":"Unified scheduled / all"}
assert live_jobs(active,[])==[active]
assert not live_jobs(active,[{"name":"live_races","status":"completed","conclusion":"skipped"}])
assert not live_jobs(active,[{"name":"live_races / test","status":"completed","conclusion":"failure"}])
assert not live_jobs({**active,"display_title":"Unified pilot / all"},[])
assert not live_jobs({**active,"display_title":"Unified live / programs"},[])
assert live_jobs(active,[{"name":"live_races / test","status":"in_progress","conclusion":None}])==[active]
finished={"name":"live_races / collect","status":"completed","conclusion":"success","started_at":(now-dt.timedelta(minutes=3)).isoformat()}
assert busy(live_jobs(active,[finished]),now)
print("PASS exact live lane and recent collector guards")

from race_collection_watchdog import pages_busy
assert pages_busy([run],now)
assert not pages_busy([{**run,"event":"pull_request"}],now)
assert not pages_busy([{**run,"status":"completed","conclusion":"skipped","updated_at":now.isoformat()}],now)
assert pages_busy([{**run,"status":"completed","conclusion":"failure","updated_at":now.isoformat()}],now)
assert not pages_busy([{**run,"status":"completed","conclusion":"success","updated_at":(now-dt.timedelta(minutes=6)).isoformat()}],now)
print("PASS independent Pages recovery guards")

from race_collection_watchdog import supplement_windows,lane_blocked
assert supplement_windows(now)[0] is None and supplement_windows(now)[1]
assert supplement_windows(now.replace(hour=18,minute=16))[0].hour==18
assert supplement_windows(now.replace(hour=19,minute=16))[0] is None
assert supplement_windows(now.replace(hour=6,minute=16))[0].hour==6
assert not supplement_windows(now.replace(hour=6,minute=16))[1]
assert lane_blocked([run],now)
assert not lane_blocked([{**run,"status":"completed","conclusion":"skipped","updated_at":now.isoformat()}],now)
assert lane_blocked([{**run,"status":"completed","conclusion":"success","updated_at":now.isoformat()}],now)
print("PASS independent supplement windows and duplicate guards")

from race_collection_watchdog import missing_programs
with TemporaryDirectory() as tmp:
    root=Path(tmp); coverage=root/"coverage";coverage.mkdir();program=root/"program";day=now.strftime("%Y%m%d");(program/day).mkdir(parents=True)
    doc={"date":now.date().isoformat(),"observed_at":now.isoformat(),"venues":{"12":{"schedule_status":"parsed","races":{"1":"missed","2":"pending","3":"cancelled","4":"complete"}},"15":{"schedule_status":"unverified","races":{"1":"pending"}}}}
    (coverage/(day+".json")).write_text(json.dumps(doc));(program/day/"12-04.json").write_text("{}")
    assert missing_programs(now,coverage,program)==["12-01.json","12-02.json"]
    assert missing_programs(now+dt.timedelta(minutes=16),coverage,program)==[]
    assert missing_programs(now.replace(hour=6),coverage,program)==[]
    (program/day/"12-01.json").write_text("{}");(program/day/"12-02.json").write_text("{}")
    assert missing_programs(now,coverage,program)==[]
print("PASS partial program gap detection and cancellation guards")
