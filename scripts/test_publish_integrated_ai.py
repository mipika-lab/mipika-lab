import datetime as dt
import subprocess
import unittest
from unittest.mock import Mock, patch
from publish_integrated_ai import refresh_deadlines, JST

class DeadlineRefreshTests(unittest.TestCase):
    def setUp(self):
        self.day="2026-12-12"
        self.now=dt.datetime(2026,12,12,12,tzinfo=JST)
        self.data={"date":self.day,"venues":{}}

    def test_fresh_feed_no_network(self):
        load=Mock(return_value=(self.data,self.now-dt.timedelta(seconds=300)))
        with patch("publish_integrated_ai.subprocess.run") as run:
            self.assertEqual(refresh_deadlines(self.day,load,self.now,8),load.return_value)
            run.assert_not_called()

    def test_shared_stale_feed_does_not_start_duplicate_network_fetch(self):
        load=Mock(return_value=(self.data,self.now-dt.timedelta(seconds=301)))
        with patch("publish_integrated_ai.subprocess.run") as run:
            self.assertIsNone(refresh_deadlines(self.day,load,self.now,8,False))
            run.assert_not_called()

    def test_shared_fresh_feed_is_reused(self):
        load=Mock(return_value=(self.data,self.now-dt.timedelta(seconds=10)))
        with patch("publish_integrated_ai.subprocess.run") as run:
            self.assertEqual(refresh_deadlines(self.day,load,self.now,8,False),load.return_value)
            run.assert_not_called()

    def test_timeout_fails_closed(self):
        load=Mock(return_value=(self.data,self.now-dt.timedelta(seconds=301)))
        with patch("publish_integrated_ai.subprocess.run",side_effect=subprocess.TimeoutExpired("refresh",8)) as run:
            self.assertIsNone(refresh_deadlines(self.day,load,self.now,8))
            self.assertEqual(run.call_args.kwargs["timeout"],8)

    def test_missing_feed_can_recover(self):
        load=Mock(side_effect=[FileNotFoundError(),(self.data,self.now)])
        with patch("publish_integrated_ai.subprocess.run") as run, patch("publish_integrated_ai.dt.datetime",wraps=dt.datetime) as clock:
            clock.now.return_value=self.now
            self.assertEqual(refresh_deadlines(self.day,load,self.now,8),(self.data,self.now))
            run.assert_called_once()

    def test_invalid_refresh_rejected(self):
        for data,stamp in [({"date":"2026-12-11"},self.now),(self.data,self.now+dt.timedelta(seconds=1)),(self.data,self.now-dt.timedelta(seconds=301)),(self.data,self.now.replace(tzinfo=None))]:
            with self.subTest(data=data,stamp=stamp):
                load=Mock(return_value=(data,stamp))
                with patch("publish_integrated_ai.subprocess.run"),patch("publish_integrated_ai.dt.datetime",wraps=dt.datetime) as clock:
                    clock.now.return_value=self.now
                    self.assertIsNone(refresh_deadlines(self.day,load,self.now,8))

class PartialGuardTests(unittest.TestCase):
    def test_guard_all_venues(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from publish_integrated_ai import newer_partial_blocks
        with TemporaryDirectory() as directory:
            full=Path(directory)/"full.json"
            partial=Path(directory)/"partial.json"
            for venue in range(1,25):
                base=dict(date="2026-12-12",venue=venue,race=7,source="official_pre_race",observed_at="2026-12-12T13:10:00+09:00")
                full.write_text(json.dumps(base))
                partial.unlink(missing_ok=True)
                self.assertFalse(newer_partial_blocks(full,partial))
                for changes,expected in [
                    (dict(observed_at="2026-12-12T13:09:00+09:00"),False),
                    ({},True),
                    (dict(observed_at="2026-12-12T13:11:00+09:00"),True),
                    (dict(observed_at="2026-12-12T13:09:00+09:00",withdrawal={"lanes":[5]}),True),
                    (dict(venue=venue%24+1),True),
                    (dict(source="official_post_deadline"),True),
                    (dict(observed_at="invalid"),True)]:
                    with self.subTest(venue=venue,changes=changes):
                        partial.write_text(json.dumps(dict(base,**changes)))
                        self.assertEqual(newer_partial_blocks(full,partial),expected)
                partial.write_text("{")
                self.assertTrue(newer_partial_blocks(full,partial))

class NoPendingRefreshTests(unittest.TestCase):
    def test_only_unpublished_candidates_require_refresh(self):
        import os,json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import publish_integrated_ai as ai
        previous=Path.cwd()
        fixed=dt.datetime(2026,12,14,12,tzinfo=JST)
        with TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                snapshots=Path("data/exhibition/20261214")
                snapshots.mkdir(parents=True)
                (snapshots/"01-01.json").write_text("{}")
                public=Path("data/ai-predictions/20261214.json")
                public.parent.mkdir(parents=True)
                public.write_text(json.dumps(dict(date="2026-12-14",predictions=[dict(venue=1,race=1)])))
                with patch.object(ai.dt,"datetime",wraps=dt.datetime) as clock,patch.object(ai,"refresh_deadlines",return_value=None) as refresh:
                    clock.now.return_value=fixed
                    ai.main()
                    refresh.assert_not_called()
                    (snapshots/"01-02.json").write_text("{}")
                    ai.main()
                    refresh.assert_called_once()
                    refresh.reset_mock()
                    (snapshots/"01-02.json").unlink()
                    private=Path(".local/ai-predictions/20261214")
                    private.mkdir(parents=True)
                    (private/"01-03.json").write_text("{}")
                    ai.main()
                    refresh.assert_called_once()
            finally:
                os.chdir(previous)

class NewPredictionCycleTests(unittest.TestCase):
    def test_real_new_prediction_and_immutable_existing_feed(self):
        import os,json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from collections import Counter
        import publish_integrated_ai as ai
        previous=Path.cwd()
        fixed=dt.datetime(2026,12,14,12,tzinfo=JST)
        day="2026-12-14"
        with TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                entries=[dict(lane=i,registration=str(5000+i),motor_number=i) for i in range(1,7)]
                def put(path,data):
                    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data))
                put("data/programs/20261214/01-01.json",dict(date=day,venue=1,race=1,deadline="12:30",entries=entries))
                put("data/exhibition/20261214/01-01.json",dict(date=day,venue=1,race=1,source="official_pre_race",observed_at=day+"T11:55:00+09:00",entries=[dict(e,exhibition_time=6.7) for e in entries]))
                put("data/deadlines/20261214.json",dict(date=day,collected_at=fixed.isoformat(),venues={"1":dict(status="parsed",races={"1":"12:30"},cancelled_races=[])}))
                with patch.object(ai.dt,"datetime",wraps=dt.datetime) as clock,patch.object(ai,"prepare_history",return_value=([],{},Counter(),Counter())):
                    clock.now.return_value=fixed
                    ai.main(1,75,False)
                    public=Path("data/ai-predictions/20261214.json")
                    self.assertTrue(public.exists())
                    first=public.read_bytes()
                    rows=json.loads(first)["predictions"]
                    self.assertEqual(len(rows),1)
                    self.assertEqual(len(set(rows[0]["main"]+rows[0]["upset"])),10)
                    ai.main(1,75,False)
                    self.assertEqual(public.read_bytes(),first)
            finally:
                os.chdir(previous)

if __name__=="__main__":unittest.main()
