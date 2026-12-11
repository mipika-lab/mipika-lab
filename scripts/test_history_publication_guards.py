import unittest, pathlib, tempfile, os, json, datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch
WORKFLOW=pathlib.Path(__file__).resolve().parents[1]/".github/workflows/run-incremental-history-v2.yml"
def block(job):
    lines=WORKFLOW.read_text().splitlines()
    start=next(i for i,x in enumerate(lines) if x=="  "+job+":")
    begin=next(i for i in range(start,len(lines)) if lines[i].strip()=="python - <<'PY'")
    end=next(i for i in range(begin+1,len(lines)) if lines[i].strip()=="PY")
    return "\n".join(x[10:] for x in lines[begin+1:end])
class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.cwd=os.getcwd()
        os.chdir(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(os.chdir,self.cwd)
    def write(self,path,value):
        p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value))
    def test_assignment_legacy_date_and_stale(self):
        now=datetime.datetime.now(ZoneInfo("Asia/Tokyo"))
        old={"collected_at":now.date().isoformat(),"sections":{}}
        new={"racer_id":5264,"collected_at":now.isoformat(),"sections":{k:{"status":"explicit_empty","tables":[]} for k in ("本日出走予定","出場予定")}}
        self.write("data/assignment-v2.json",old);self.write("assignment-incoming/assignment-preview.json",new)
        exec(block("publish-assignment"),{})
        self.assertEqual(json.loads(pathlib.Path("data/assignment-v2.json").read_text())["collected_at"],new["collected_at"])
        old["collected_at"]=(now+datetime.timedelta(hours=1)).isoformat()
        self.write("data/assignment-v2.json",old)
        with self.assertRaises(ValueError):exec(block("publish-assignment"),{})
    def test_schedule_noop_and_changed_race(self):
        now=datetime.datetime.now(ZoneInfo("Asia/Tokyo"))
        name=now.strftime("%Y%m%d")+".json"
        old={"date":now.date().isoformat(),"racer_id":5264,"collected_at":(now-datetime.timedelta(seconds=30)).isoformat(),"races":[{"status":"scheduled","race":1}]}
        new=dict(old,collected_at=now.isoformat())
        dest="data/live_v2/"+name;src="schedule-incoming/"+name
        self.write(dest,old);self.write(src,new)
        with self.assertRaises(SystemExit):exec(block("publish-schedule"),{})
        self.assertEqual(json.loads(pathlib.Path(dest).read_text()),old)
        new["races"]=[{"status":"finished","race":1}]
        self.write(src,new);exec(block("publish-schedule"),{})
        self.assertEqual(json.loads(pathlib.Path(dest).read_text()),new)
if __name__=="__main__":unittest.main()
