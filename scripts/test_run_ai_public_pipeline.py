import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from run_ai_public_pipeline import run_pipeline
from publish_ai_predictions import build

JST=dt.timezone(dt.timedelta(hours=9))
class PipelineTests(unittest.TestCase):
    def test_public_feed_never_contains_private_stats(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            now=dt.datetime(2026,12,4,12,tzinfo=JST)
            day=now.date()
            record=dict(date="2026-12-04",venue=1,race=1,status="pre_deadline_prediction",
                        observed_at="2026-12-04T11:00:00+09:00",deadline="2026-12-04T13:00:00+09:00",
                        main=["1-2-3","1-2-4","1-3-2","1-3-4","1-4-2","1-4-3"],
                        upset=["2-1-3","2-1-4","2-3-1","2-3-4"],
                        hit_rate=99,judgment={"hit":True})
            path=root/"private"/"20261204"/"01-01.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(record))
            with patch("run_ai_public_pipeline.batch",return_value=dict(created=0,already_exists=1,skipped=0,failed=[])):
                summary=run_pipeline(day,root/"programs",root/"snapshots",root/"results",root/"cycles.json",root/"private",root/"public",now)
            self.assertEqual(summary["published"],1)
            feed=json.loads((root/"public"/"20261204.json").read_text())
            self.assertEqual(len(feed["predictions"]),1)
            self.assertNotIn("hit_rate",json.dumps(feed))
            self.assertNotIn("judgment",json.dumps(feed))

    def test_never_publish_after_failed_prediction(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch("run_ai_public_pipeline.batch",return_value=dict(created=0,already_exists=0,skipped=0,failed=[{"race":"01-01"}])):
                with self.assertRaises(ValueError):
                    run_pipeline(dt.date(2026,12,4),root,root,root,root,root/"private",root/"public",dt.datetime(2026,12,4,12,tzinfo=JST))
            self.assertFalse((root/"public").exists())

    def test_corrupt_prediction_and_result_do_not_block_valid_feed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            day="2026-12-04"
            pred=root/"private"/"20261204"
            results=root/"results"/"20261204"
            pred.mkdir(parents=True)
            results.mkdir(parents=True)
            record=dict(date=day,venue=1,race=2,status="pre_deadline_prediction",
                        observed_at="2026-12-04T11:00:00+09:00",deadline="2026-12-04T13:00:00+09:00",
                        main=["1-2-3","1-2-4","1-3-2","1-3-4","1-4-2","1-4-3"],
                        upset=["2-1-3","2-1-4","2-3-1","2-3-4"])
            (pred/"01-01.json").write_text("{")
            (pred/"01-02.json").write_text(json.dumps(record))
            (pred/"01-03.json").write_text(json.dumps(dict(record,race=3,main=None)))
            (results/"01-02.json").write_text("{")
            feed=build(root/"private",root/"results",day)
            self.assertEqual([x["race"] for x in feed["predictions"]],[2])
            self.assertNotIn("judgment",json.dumps(feed))


class DeadlineReconciliationTests(unittest.TestCase):
    def exercise(self, venue=13, old="11:28", verified="11:30", now="11:29", wrong_race=False, wrong_racer=False):
        from run_live_ai_prediction import run
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            day="2026-12-12"
            entries=[dict(lane=i,registration=str(5000+i),motor_number=i) for i in range(1,7)]
            program=dict(date=day,venue=venue,race=3,deadline=old,entries=entries)
            snapshot=dict(date=day,venue=venue,race=4 if wrong_race else 3,
                          source="official_pre_race",observed_at=day+"T11:20:00+09:00",
                          entries=[dict(e,exhibition_time=6.7) for e in entries])
            if wrong_racer:
                snapshot["entries"][0]["registration"]="9999"
            p=root/"program.json"
            s=root/"snapshot.json"
            p.write_text(json.dumps(program))
            s.write_text(json.dumps(snapshot))
            clock=dt.datetime.fromisoformat(day+"T"+now+":00+09:00")
            from collections import Counter
            dest=run(p,s,root/"results",root/"cycles.json",root/"out",clock,
                     verified_deadline=verified,history_context=([],{},Counter(),Counter()))
            return json.loads(dest.read_text())

    def test_changed_official_deadline(self):
        record=self.exercise()
        self.assertEqual(record["deadline"],"2026-12-12T11:30:00+09:00")
        self.assertEqual(len(set(record["main"]+record["upset"])),10)

    def test_reject_at_or_after_official_deadline(self):
        for now in ("11:30","11:31"):
            with self.subTest(now=now), self.assertRaisesRegex(ValueError,"Race deadline passed"):
                self.exercise(now=now)
        with self.assertRaisesRegex(ValueError,"Race deadline passed"):
            self.exercise(old="11:35",verified="11:28",now="11:29")

    def test_reject_wrong_race_or_racer(self):
        with self.assertRaisesRegex(ValueError,"Snapshot race mismatch"):
            self.exercise(wrong_race=True)
        with self.assertRaisesRegex(ValueError,"Racer identity mismatch"):
            self.exercise(wrong_racer=True)

    def test_all_24_venues_unchanged_and_changed_deadlines(self):
        for venue in range(1,25):
            for old in ("11:28","11:30"):
                with self.subTest(venue=venue,old=old):
                    record=self.exercise(venue=venue,old=old)
                    self.assertEqual(record["venue"],venue)
                    self.assertEqual(record["deadline"],"2026-12-12T11:30:00+09:00")
                    self.assertEqual(len(set(record["main"]+record["upset"])),10)

if __name__=="__main__":unittest.main()
