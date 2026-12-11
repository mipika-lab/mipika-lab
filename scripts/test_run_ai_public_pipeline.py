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

if __name__=="__main__":unittest.main()
