import unittest
import datetime as dt
import tempfile
import json
from pathlib import Path
from batch_exhibition import pending,JST

class BatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.now=dt.datetime(2026,12,1,10,25,tzinfo=JST)
        self.target={"date":"2026-12-01","venue":13,"race":1,"deadline":"10:38"}
        self.entries=[dict(lane=i,registration=str(5000+i),motor_number=i,exhibition_time=6.8) for i in range(1,7)]
        self.programs={(13,1):{"entries":self.entries}}
        self.data=dict(self.target,schema_version=1,source="official_pre_race",observed_at=self.now.isoformat(),entries=[dict(e) for e in self.entries],entry={"status":"order_only","order":[1,2,3,4,5,6],"slow_count":None})
        self.path=self.root/"20261201"/"13-01.json"
        self.path.parent.mkdir()
    def check(self,expected,save=True):
        if save: self.path.write_text(json.dumps(self.data))
        self.assertEqual(pending([self.target],self.root,self.now,self.programs),expected)
    def test_missing(self): self.check([self.target],False)
    def test_valid(self): self.check([])
    def test_wrong_racer(self):
        self.data["entries"][0]["registration"]="9999"
        self.check([self.target])
    def test_wrong_motor(self):
        self.data["entries"][0]["motor_number"]=99
        self.check([self.target])
    def test_bad_time(self):
        self.data["entries"][0]["exhibition_time"]=0
        self.check([self.target])
    def test_bad_order(self):
        self.data["entry"]["order"]=[1,1,2,3,4,5]
        self.check([self.target])
    def test_corrupt(self):
        self.path.write_text("{")
        self.check([self.target],False)
    def test_future(self):
        self.data["observed_at"]=(self.now+dt.timedelta(minutes=1)).isoformat()
        self.check([self.target])
if __name__=="__main__": unittest.main(verbosity=2)
