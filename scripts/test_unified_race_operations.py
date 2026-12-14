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
        self.assertEqual([k for k in LANES if p[k]],["live_races","qualification"])
        p=plan(self.now.replace(hour=18,minute=7),"schedule","scheduled","all",True,True,"7,22,37,52 9-16,19-21 * * *")
        self.assertTrue(p["programs"])
        self.assertEqual(p["target"],"tomorrow")
if __name__=="__main__":unittest.main()
