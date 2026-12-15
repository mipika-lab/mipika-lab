import datetime as dt
import unittest
from plan_unified_race_operations import plan,LANES,JST
class PlanTest(unittest.TestCase):
    def setUp(self):self.now=dt.datetime(2026,12,14,17,3,tzinfo=JST)
    def test_disabled(self):
        for event,mode,enabled,approved in [("pull_request","live",True,True),("workflow_dispatch","plan",True,True),("workflow_dispatch","live",False,True),("workflow_dispatch","live",True,False)]:
            self.assertFalse(any(plan(self.now,event,mode,"all",enabled,approved)[k] for k in LANES))
    def test_manual(self):
        p=plan(self.now,"workflow_dispatch","live","all",True,True)
        self.assertTrue(all(p[k] for k in LANES))
        p=plan(self.now,"workflow_dispatch","live","live_races",True,True)
        self.assertEqual([k for k in LANES if p[k]],["live_races"])
    def test_schedule(self):
        p=plan(self.now,"schedule","scheduled","all",True,True,"3-58/5 0-14,22-23 * * *")
        self.assertEqual([k for k in LANES if p[k]],["live_races"])
        p=plan(self.now,"schedule","scheduled","all",True,True,"4-59/5 0-14,22-23 * * *")
        self.assertEqual([k for k in LANES if p[k]],["qualification"])
        p=plan(self.now.replace(hour=18,minute=7),"schedule","scheduled","all",True,True,"7,22,37,52 9-16 * * *")
        self.assertTrue(p["programs"])
        self.assertTrue(p["top3"])
        self.assertEqual(p["target"],"tomorrow")
    def test_dedicated_schedules(self):
        for schedule,lane in [("20 22 * * *","fl_periods"),("35 21,23,3,7,12,14 * * *","fl_cards"),("35 9,12,14,21 * * *","top3"),("15 9,12,14,21 * * *","programs")]:
            p=plan(self.now,"schedule","scheduled","all",True,True,schedule)
            self.assertTrue(p[lane])
    def test_history_and_assignment(self):
        for cron,assignment in [("3,13,23,33,43,53 * * * *",False),("0 10 * * 5",True)]:
            p=plan(self.now,"schedule","scheduled","all",True,True,cron)
            self.assertTrue(p["history"])
            self.assertEqual(p["assignment"],assignment)
            self.assertFalse(p["live_races"])
        self.assertFalse(plan(self.now,"schedule","scheduled","all",False,True,"0 10 * * 5")["history"])
    def test_pilot_main_only_and_approval(self):
        p=plan(self.now,"workflow_dispatch","pilot","all",False,True)
        self.assertTrue(all(p[k] for k in LANES))
        self.assertTrue(p["assignment"])
        for approved,ref in [(False,"refs/heads/main"),(True,"refs/heads/feature")]:
            self.assertFalse(any(plan(self.now,"workflow_dispatch","pilot","all",False,approved,ref=ref)[k] for k in LANES))
        self.assertFalse(any(plan(self.now,"workflow_dispatch","live","all",False,True)[k] for k in LANES))
if __name__=="__main__":unittest.main()
