import unittest
import tempfile
import os
import json
from pathlib import Path
import datetime as dt
from unittest.mock import patch
import collect_race_conditions as c
DAY="2026-12-02"
NOW=dt.datetime.fromisoformat(DAY+"T12:00:00+09:00")
def row(v,n,t,status="scheduled"):
    return dict(venue=v,race=n,deadline=t,status=status)
class CoverageTest(unittest.TestCase):
    def test_all_venues_and_overlapping_windows(self):
        rows=[row(v,n,t) for v in range(1,25) for n,t in [(1,"12:05"),(2,"12:14"),(3,"12:40")]]
        rows.append(row(1,4,None,"cancelled"))
        with patch.object(c,"exhibition_status",return_value="pending"):
            targets=c.select_targets(rows,DAY,NOW)
        self.assertEqual(len(targets),48)
        self.assertEqual({r["venue"] for r in targets},set(range(1,25)))
    def test_twenty_minute_window(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:25"),row(1,3,"12:31")]
        with patch.object(c,"exhibition_status",return_value="pending"):
            self.assertEqual(c.select_targets(rows,DAY,NOW),rows[:1])
    def test_retry_skips_complete_and_far_races(self):
        rows=[row(1,1,"12:05"),row(2,1,"12:10"),row(3,1,"12:21")]
        with patch.object(c,"exhibition_status",side_effect=["complete","pending"]):
            self.assertEqual(c.select_targets(rows,DAY,NOW,weather=False),rows[1:2])
    def test_completed_second_race_skipped(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:14"),row(1,3,"11:59")]
        with patch.object(c,"exhibition_status",return_value="complete"):
            self.assertEqual(c.select_targets(rows,DAY,NOW),rows[:1])
    def test_per_race_counts_agree(self):
        rows=[row(1,1,"12:05"),row(1,2,"12:14"),row(1,3,None,"cancelled")]
        with patch.object(c,"exhibition_status",side_effect=["complete","times_only","cancelled"]):
            result=c.venue_coverage(rows,DAY,NOW,"parsed")
        self.assertEqual(result["races"],{"1":"complete","2":"times_only","3":"cancelled"})
        self.assertEqual((result["complete"],result["times_only"],result["cancelled"]),(1,1,1))
    def test_lap_only_does_not_require_turn(self):
        rows=[dict(boat=i,lap_time=36+i/10,turn_time=None) for i in range(1,7)]
        self.assertTrue(c.lap_complete(dict(rows=rows)))
        rows[0]["lap_time"]=None
        self.assertFalse(c.lap_complete(dict(rows=rows)))
        rows[0]["lap_time"]=float("inf")
        self.assertFalse(c.lap_complete(dict(rows=rows)))
    def test_lap_duplicate_boat_rejected(self):
        rows=[dict(boat=1,lap_time=36) for _ in range(6)]
        self.assertFalse(c.lap_complete(dict(rows=rows)))
    def test_missing_past_race_not_backdated(self):
        self.assertEqual(c.exhibition_status(row(1,1,"11:59"),DAY,NOW),"missed")
    def test_previous_day_recovery_preserves_cancelled_and_cached(self):
        venues={str(v):dict(status="parsed",races={"1":"11:00","2":"12:00","3":"13:00"},cancelled_races=[3]) for v in range(1,25)}
        data=dict(date=DAY,venues=venues)
        rows=c.schedule_rows(data)
        self.assertEqual(len(rows),72)
        previous=os.getcwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                cached=Path("data/exhibition-recovered/20261202/01-02.json")
                cached.parent.mkdir(parents=True)
                cached.write_text("{}")
                def recover(r,day):
                    self.assertEqual(day,DAY)
                    self.assertEqual(r["status"],"scheduled")
                    dest=Path(f"data/exhibition-recovered/{day.replace('-','')}/{r['venue']:02}-{r['race']:02}.json")
                    dest.write_text("{}")
                with patch.object(c,"recover_missed",side_effect=recover) as mocked:
                    coverage=c.recover_and_report(DAY,data,rows,limit=8)
                self.assertEqual(mocked.call_count,8)
                self.assertEqual(sum(v["recovered"] for v in coverage.values()),9)
                self.assertEqual(sum(v["cancelled"] for v in coverage.values()),24)
                self.assertEqual(sum(v["pending"] for v in coverage.values()),0)
                self.assertEqual(sum(v["missed"] for v in coverage.values()),48)
                self.assertEqual(sum(v["unresolved_missed"] for v in coverage.values()),39)
                for v in coverage.values():
                    self.assertEqual(v["missed"],v["recovered"]+v["unresolved_missed"])
                report=json.loads(Path("data/exhibition-coverage/20261202.json").read_text())
                self.assertEqual(report["date"],DAY)
                self.assertGreater(dt.datetime.fromisoformat(report["observed_at"]),dt.datetime.fromisoformat("2026-12-03T00:00:00+09:00"))
            finally:
                os.chdir(previous)
    def test_recovery_rotates_persistent_failures(self):
        rows=[row(v,1,"11:00") for v in range(1,17)]
        data={"venues":{str(v):{"status":"parsed"} for v in range(1,17)}}
        with patch.object(c,"exhibition_status",return_value="missed"), patch.object(c,"report_coverage"), patch.object(c.Path,"exists",return_value=False), patch.object(c,"recover_missed") as recover, patch.object(c.dt,"datetime",wraps=dt.datetime) as clock:
            clock.now.return_value=NOW
            c.recover_and_report(DAY,data,rows,limit=8)
            first={call.args[0]["venue"] for call in recover.call_args_list}
            recover.reset_mock()
            clock.now.return_value=NOW+dt.timedelta(minutes=10)
            c.recover_and_report(DAY,data,rows,limit=8)
            second={call.args[0]["venue"] for call in recover.call_args_list}
        self.assertEqual(len(first),8)
        self.assertEqual(len(second),8)
        self.assertFalse(first & second)
        self.assertEqual(first | second,set(range(1,17)))
    def test_confirmed_withdrawal_explains_only_matching_missing_lanes(self):
        previous=os.getcwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                r=row(18,8,"11:50")
                entries=[dict(lane=i,registration=str(5000+i),motor_number=i,exhibition_time=None if i==6 else 6.7) for i in range(1,7)]
                p=Path("data/programs/20261202/18-08.json")
                p.parent.mkdir(parents=True)
                p.write_text(json.dumps(dict(schema_version=1,date=DAY,venue=18,race=8,entries=entries)))
                q=Path("data/exhibition-partial/20261202/18-08.json")
                q.parent.mkdir(parents=True)
                d=dict(schema_version=1,date=DAY,venue=18,race=8,source="official_pre_race",source_url="https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd=20261202&jcd=18&rno=8",observed_at=DAY+"T11:40:00+09:00",entries=entries,entry=dict(status="partial_order",order=[1,2,3,4,5],st_by_lane={str(i):".12" for i in range(1,6)}),withdrawal=dict(lanes=[6],source="official_post_deadline",source_url="https://www.boatrace.jp/owpc/pc/race/odds3t?hd=20261202&jcd=18&rno=8",observed_at=NOW.isoformat()))
                q.write_text(json.dumps(d))
                self.assertTrue(c.withdrawal_complete(r,DAY,NOW))
                with patch.object(c,"recover_missed") as recover:
                    result=c.recover_and_report(DAY,{"venues":{"18":{"status":"parsed"}}},[r])
                    recover.assert_not_called()
                self.assertEqual(result["18"]["withdrawal_complete_races"],[8])
                self.assertEqual(result["18"]["unresolved_missed"],0)
                d["entries"][4]["exhibition_time"]=None
                q.write_text(json.dumps(d))
                self.assertFalse(c.withdrawal_complete(r,DAY,NOW))
            finally:
                os.chdir(previous)
    def test_latest_weather_for_upcoming_races_only(self):
        weather=dict(date=DAY,venue=21,observation_race=1,requested_race=1,collected_at=DAY+"T11:59:00+09:00",wind_speed_mps=3)
        rows=[row(21,1,"11:45"),row(21,2,"12:15"),row(21,3,"12:45"),row(22,2,"12:15"),row(21,4,None,"cancelled")]
        rows[0]["water_weather"]=weather
        c.fill_weather_from_prior(rows,DAY,NOW)
        self.assertEqual(rows[1]["water_weather"]["observation_race"],1)
        self.assertEqual(rows[2]["water_weather"]["requested_race"],3)
        self.assertEqual(rows[2]["water_weather"]["collected_at"],weather["collected_at"])
        self.assertNotIn("water_weather",rows[3])
        self.assertNotIn("water_weather",rows[4])
    def test_coverage_heartbeat_and_immediate_data_change(self):
        previous=os.getcwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                data={"venues":{"1":{"status":"parsed"}}}
                with patch.object(c.dt,"datetime",wraps=dt.datetime) as clock:
                    clock.now.return_value=NOW
                    c.report_coverage(DAY,data,[])
                    report=Path("data/exhibition-coverage/20261202.json")
                    first=report.read_bytes()
                    clock.now.return_value=NOW+dt.timedelta(seconds=13)
                    c.report_coverage(DAY,data,[])
                    self.assertEqual(first,report.read_bytes())
                    data["venues"]["1"]["status"]="unverified"
                    c.report_coverage(DAY,data,[])
                    changed=report.read_bytes()
                    self.assertNotEqual(first,changed)
                    clock.now.return_value=NOW+dt.timedelta(minutes=5,seconds=12)
                    c.report_coverage(DAY,data,[])
                    self.assertEqual(changed,report.read_bytes())
                    clock.now.return_value=NOW+dt.timedelta(minutes=5,seconds=13)
                    c.report_coverage(DAY,data,[])
                    self.assertNotEqual(changed,report.read_bytes())
            finally:
                os.chdir(previous)
    def test_today_recovery_precedes_yesterday(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as temp:
            previous=os.getcwd()
            try:
                os.chdir(temp)
                past=Path("data/deadlines/20261201.json")
                past.parent.mkdir(parents=True)
                past.write_text(json.dumps({"date":"2026-12-01","venues":{}}))
                dest=Path("data/race-conditions/20261202.json")
                with patch.object(c,"recover_and_report",return_value={"18":{"unresolved_missed":1}}) as recovery, patch.object(c,"attach_tides",side_effect=lambda x:x), patch.object(c,"attach_official",side_effect=lambda x:x):
                    c.finish_conditions(DAY,{"venues":{}},[],dest)
                    recovery.assert_called_once_with(DAY,{"venues":{}},[])
            finally:
                os.chdir(previous)
    def test_recovered_publication_precedes_optional_weather(self):
        with tempfile.TemporaryDirectory() as temp:
            previous=os.getcwd()
            try:
                os.chdir(temp)
                calls=[]
                with patch.dict(os.environ,{"RACE_PRIORITY_CHECKPOINT":"1"}), patch.object(c,"recover_and_report",side_effect=lambda *a,**k: calls.append("recover") or {"18":{"unresolved_missed":1}}), patch.object(c.subprocess,"run",side_effect=lambda *a,**k: calls.append("publish")), patch.object(c,"fill_weather_from_prior",side_effect=lambda *a: calls.append("weather")), patch.object(c,"attach_tides",side_effect=lambda x:x), patch.object(c,"attach_official",side_effect=lambda x:x):
                    c.finish_conditions(DAY,{"venues":{}},[],Path("data/race-conditions/20261202.json"))
                self.assertEqual(calls,["recover","publish","weather"])
            finally:
                os.chdir(previous)
    def test_snapshot_ignores_only_timestamp(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/"snapshot.json"
            payload={"observed_at":NOW.isoformat(),"entries":[{"lane":1,"parts_replaced":"","exhibition_time":6.75}],"entry":{"order":[1,2,3,4,5,6]}}
            self.assertTrue(c.save_changed_snapshot(dest,payload))
            first=dest.read_bytes()
            payload["observed_at"]=(NOW+dt.timedelta(seconds=13)).isoformat()
            self.assertFalse(c.save_changed_snapshot(dest,payload))
            self.assertEqual(first,dest.read_bytes())
            payload["entries"][0]["parts_replaced"]="ピストン"
            self.assertTrue(c.save_changed_snapshot(dest,payload))
            payload["entries"][0]["exhibition_time"]=6.70
            self.assertTrue(c.save_changed_snapshot(dest,payload))
            payload["entry"]["order"]=[2,1,3,4,5,6]
            self.assertTrue(c.save_changed_snapshot(dest,payload))
    def test_priority_checkpoint_reports_before_publish(self):
        from unittest.mock import Mock
        calls=Mock()
        with patch.object(c,"report_coverage",calls.report), patch.object(c.subprocess,"run",calls.publish), patch.dict(os.environ,{"RACE_PRIORITY_CHECKPOINT":"1"}):
            c.priority_checkpoint(DAY,{},[],calls.worker)
        self.assertEqual([x[0] for x in calls.mock_calls],["report","worker.start","publish"])
        calls.publish.assert_called_once_with(["bash","scripts/publish-race-priority.sh",DAY],check=True,env={**os.environ,"RACE_PRIORITY_CHECKPOINT":"1","PRIORITY_ROUTINE_CHECKPOINT":"1"})

    def test_ai_worker_does_not_block_or_duplicate(self):
        from threading import Event
        entered=Event()
        release=Event()
        worker=c.PriorityAI()
        def slow():
            entered.set()
            if not release.wait(5): raise AssertionError("AI worker not released")
        try:
            with patch.object(worker,"generate",side_effect=slow) as generate:
                worker.start()
                self.assertTrue(entered.wait(2))
                original=worker.future
                worker.start()
                self.assertIs(worker.future,original)
                self.assertFalse(original.done())
                self.assertEqual(generate.call_count,1)
        finally:
            release.set()
            worker.finish()

    def test_ai_worker_timeout_is_handled(self):
        with patch.object(c.subprocess,"run",side_effect=c.subprocess.TimeoutExpired("ai",50)) as run:
            c.PriorityAI.generate()
        run.assert_called_once_with(["python","scripts/publish_integrated_ai.py","--shared-deadlines-only","--refresh-timeout","1","--budget","45"],timeout=50,check=False)

    def test_priority_checkpoint_without_workflow_does_not_publish(self):
        from unittest.mock import Mock
        worker=Mock()
        with patch.object(c,"report_coverage") as report, patch.object(c.subprocess,"run") as publish, patch.dict(os.environ,{"RACE_PRIORITY_CHECKPOINT":"0"}):
            c.priority_checkpoint(DAY,{},[],worker)
        report.assert_called_once()
        publish.assert_not_called()
        worker.start.assert_not_called()
    def test_partial_withdrawal_evidence_survives_failed_refresh_and_recovery(self):
        previous=os.getcwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                entries=[dict(lane=i,exhibition_time=None if i in (4,5) else 6.7) for i in range(1,7)]
                dest=Path("data/exhibition-partial/20261202/19-07.json")
                url="https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd=20261202&jcd=19&rno=7"
                evidence=dict(lanes=[4,5],source="official_pre_race",source_url="https://www.boatrace.jp/owpc/pc/race/odds3t?hd=20261202&jcd=19&rno=7",observed_at=NOW.isoformat())
                entry=dict(status="partial_order",order=[1,2,3,6],st_by_lane={"1":".12"})
                c.save_partial(DAY,19,7,url,NOW,entries,"official_pre_race",entry,evidence)
                self.assertEqual(json.loads(dest.read_text())["withdrawal"],evidence)
                c.save_partial(DAY,19,7,url,NOW+dt.timedelta(seconds=10),entries,"official_pre_race",entry)
                self.assertEqual(json.loads(dest.read_text())["withdrawal"],evidence)
                c.save_partial(DAY,19,7,url,NOW+dt.timedelta(hours=1),entries,"official_post_deadline",entry)
                before=json.loads(dest.read_text())
                self.assertEqual(before["source"],"official_pre_race")
                recovered=dict(evidence,source="official_post_deadline",observed_at=(NOW+dt.timedelta(hours=1)).isoformat())
                c.save_partial(DAY,19,7,url,NOW+dt.timedelta(hours=1),entries,"official_post_deadline",entry,recovered)
                after=json.loads(dest.read_text())
                self.assertEqual(after["source"],before["source"])
                self.assertEqual(after["observed_at"],before["observed_at"])
                self.assertEqual(after["withdrawal"],recovered)
                wrong=dict(recovered,source_url=evidence["source_url"].replace("rno=7","rno=8"),observed_at=(NOW+dt.timedelta(hours=2)).isoformat())
                c.save_partial(DAY,19,7,url,NOW+dt.timedelta(hours=2),entries,"official_post_deadline",entry,wrong)
                self.assertEqual(json.loads(dest.read_text())["withdrawal"],recovered)
                c.save_partial(DAY,19,7,url,NOW,entries,"official_pre_race",entry,evidence)
                self.assertEqual(json.loads(dest.read_text())["withdrawal"],recovered)
            finally:
                os.chdir(previous)

    def test_priority_batch_policy(self):
        from priority_publication_due import due
        last=NOW.timestamp()-30
        deadlines={"venues":{"21":{"status":"parsed","races":{"2":"12:15","3":"12:02"}}}}
        routine=["data/exhibition/20261202/21-02.json"]
        self.assertFalse(due(NOW,last,routine,DAY,deadlines))
        self.assertTrue(due(NOW,None,routine,DAY,deadlines))
        self.assertTrue(due(NOW,last-90,routine,DAY,deadlines))
        self.assertTrue(due(NOW,last,["data/exhibition/20261202/21-03.json"],DAY,deadlines))
        self.assertTrue(due(NOW,last,["data/ai-predictions/20261202.json"],DAY,deadlines))
        self.assertTrue(due(NOW,last,["data/deadlines/20261202.json"],DAY,deadlines))
        self.assertFalse(due(NOW,last,["data/entry-alerts/20261202.json"],DAY,deadlines,False))
        self.assertTrue(due(NOW,last,["data/entry-alerts/20261202.json"],DAY,deadlines,True))
    def test_expired_times_only_recovery(self):
        rows=[row(1,1,"11:50"),row(1,2,"12:10")]
        data={"venues":{"1":{"status":"parsed"}}}
        with patch.object(c,"exhibition_status",return_value="times_only"), patch.object(c,"report_coverage"), patch.object(c.Path,"exists",return_value=False), patch.object(c,"withdrawal_complete",return_value=False), patch.object(c,"recover_missed") as recover, patch.object(c.dt,"datetime",wraps=dt.datetime) as clock:
            clock.now.return_value=NOW
            c.recover_and_report(DAY,data,rows)
            recover.assert_called_once_with(rows[0],DAY)
    def test_recovery_capacity_bounded(self):
        rows=[row(v,n,"11:00") for v in range(1,13) for n in (1,2,3)]
        with patch.object(c,"exhibition_status",return_value="missed"), patch.object(c,"report_coverage"), patch.object(c.Path,"exists",return_value=False), patch.object(c,"withdrawal_complete",return_value=False), patch.object(c,"recover_missed") as recover, patch.object(c.dt,"datetime",wraps=dt.datetime) as clock:
            clock.now.return_value=NOW
            c.recover_and_report(DAY,{},rows)
            self.assertEqual(recover.call_count,24)
            self.assertEqual(len({(call.args[0]["venue"],call.args[0]["race"]) for call in recover.call_args_list}),24)
            recover.reset_mock()
            with patch.object(c.time,"monotonic",side_effect=[0,0,46,46]):
                c.recover_and_report(DAY,{},rows)
            self.assertEqual(recover.call_count,4)
    def test_weather_recovery_includes_middle_races_and_prior_observations(self):
        rows=[row(1,1,"11:00"),row(1,4,"11:15"),row(1,7,"11:30"),row(1,8,"11:45"),row(1,9,"11:58"),row(1,10,"12:10"),row(1,11,None,"cancelled")]
        rows[0]["water_weather"]={"observation_race":1}
        rows[2]["water_weather"]={"observation_race":6}
        rows[3]["water_weather"]={"observation_race":8}
        self.assertEqual({r["race"] for r in c.result_weather_targets(rows,DAY,NOW)},{4,7})

    def test_weather_recovery_is_bounded(self):
        rows=[row(v,3,"11:00") for v in range(1,25)]
        with patch.object(c,"collect_result_weather") as collect:
            c.recover_result_weather(rows,DAY,NOW)
            self.assertEqual(collect.call_count,12)
            self.assertEqual(len({call.args[0]["venue"] for call in collect.call_args_list}),12)
        with patch.object(c,"collect_result_weather") as collect, patch.object(c.time,"monotonic",side_effect=[0,0,36]):
            c.recover_result_weather(rows,DAY,NOW)
            self.assertEqual(collect.call_count,4)

    def test_idle_rounds_release_writer_when_only_far_races_remain(self):
        from unittest.mock import Mock
        rows=[row(1,1,"12:40")]
        with patch.object(c.dt,"datetime",wraps=dt.datetime) as clock, patch.object(c,"exhibition_status",return_value="pending"), patch.object(c,"priority_checkpoint") as checkpoint, patch.object(c,"collect"), patch.object(c.time,"sleep") as sleep:
            clock.now.return_value=NOW
            c.collect_rounds(DAY,{},rows,Mock())
            self.assertEqual(checkpoint.call_count,2)
            sleep.assert_not_called()

if __name__=="__main__":unittest.main()
