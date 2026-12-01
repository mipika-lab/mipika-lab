import unittest
import tempfile
import json
from pathlib import Path
from datetime import datetime,timedelta
from prepare_qualification_snapshot import prepare
from build_qualification_feed import JST

def fixture():
    return """<html><div class="par-racetitle_group"><h2 class="par-racetitle">Synthetic meeting</h2><dl class="racedays_group"><dd class="day"><span class="item_month">12/</span><span class="item_day">1</span></dd><dd class="day"><span class="item_day">2</span></dd></dl></div><p>更新日：2026年12月1日</p><table><tr><th>順位</th><th>登録番号</th><th>得点率</th><th>得点</th><th>減点</th><th>出走回数</th><th>備考</th></tr><tr><td>1</td><td>5001</td><td>6.00</td><td>24</td><td></td><td>4</td><td></td></tr><tr><td>2</td><td>5264</td><td>5.50</td><td>22</td><td>5</td><td>4</td><td></td></tr></table></html>"""

class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.now=datetime(2026,12,1,12,0,tzinfo=JST)
        self.review=dict(date="2026-12-01",venue=13,meeting_id="13:2026-12-01",phase="qualification_active",complete=True,rules_verified=True,observed_at=self.now.isoformat(),eligibility={"5001":True,"5264":True},slots=1,favorite_remaining=1,favorite_score_tables=[[10,8,6,4,2,1]],favorite_remaining_race_types=["normal"],rules=dict(meeting_id="13:2026-12-01",venue=13,reviewed=True,source_url="https://boatrace-amagasaki.jp/test.pdf",qualification_start="2026-12-01",qualification_end="2026-12-02",slots=1,score_tables={"normal":[10,8,6,4,2,1]}))
    def write(self,html=None):
        return prepare(fixture() if html is None else html,self.review,self.root,self.now)
    def test_end_to_end(self):
        p=self.write()
        self.assertEqual(p,self.root/"qualification"/"20261201.json")
        data=json.loads(p.read_text())
        self.assertEqual(data["rows"][1]["points"],22)
        self.assertEqual(data["meeting_id"],"13:2026-12-01")
    def test_same_timestamp_rejected(self):
        p=self.write()
        before=p.read_bytes()
        with self.assertRaises(ValueError): self.write()
        self.assertEqual(p.read_bytes(),before)
    def test_newer_snapshot(self):
        p=self.write()
        self.now+=timedelta(minutes=1)
        self.review["observed_at"]=self.now.isoformat()
        self.write()
        self.assertEqual(json.loads(p.read_text())["observed_at"],self.now.isoformat())
    def test_final_rejected(self):
        with self.assertRaises(ValueError): self.write(fixture().replace("<table>","<p>予選最終日終了時点のデータを表示しています</p><table>"))
        self.assertFalse((self.root/"qualification").exists())
    def test_other_meeting_preserved(self):
        p=self.write()
        old=json.loads(p.read_text())
        old["meeting_id"]="other"
        p.write_text(json.dumps(old))
        self.now+=timedelta(minutes=1)
        self.review["observed_at"]=self.now.isoformat()
        with self.assertRaises(ValueError): self.write()
        self.assertEqual(json.loads(p.read_text())["meeting_id"],"other")

if __name__=="__main__": unittest.main(verbosity=2)
