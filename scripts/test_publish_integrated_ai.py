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

if __name__=="__main__":unittest.main()
