import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from reconcile_historical_results import reconcile
from merge_shared_publication import merge

class ReconcileTest(unittest.TestCase):
    def test_missing_only_and_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p,r,e,s=[root/x for x in ("predictions","results","existing","staging")]
            day="2026-12-14";stamp="20261214"
            for x in (p,r/stamp,e/stamp):x.mkdir(parents=True)
            rows=[dict(date=day,venue=1,race=i) for i in range(1,5)]
            (p/(stamp+".json")).write_text(json.dumps(dict(date=day,predictions=rows)))
            (p/"20261215.json").write_text(json.dumps(dict(date="2026-12-15",predictions=[])))
            old=dict(rows[0],combination="1-2-3")
            (e/stamp/"official-results.json").write_text(json.dumps([old]))
            for i in (1,2,3):
                card=dict(rows[i-1],trifecta=dict(combination="1-2-3" if i==1 else "2-3-4",status="not_established" if i==3 else "confirmed",payout=999))
                (r/stamp/f"01-{i:02}.json").write_text(json.dumps(card))
            report=reconcile(p,r,e,s,dt.date(2026,12,15))
            self.assertEqual((report["added"],report["unresolved"]),(1,2))
            self.assertEqual(len(report["days"]),1)
            merge(s,e)
            final=json.loads((e/stamp/"official-results.json").read_text())
            self.assertEqual(final,[old,dict(rows[1],combination="2-3-4")])
            self.assertEqual(reconcile(p,r,e,root/"again",dt.date(2026,12,15))["added"],0)
            (r/stamp/"01-01.json").write_text(json.dumps(dict(rows[0],trifecta=dict(combination="3-2-1"))))
            with self.assertRaisesRegex(ValueError,"Conflicting confirmed result"):
                reconcile(p,r,e,root/"conflict",dt.date(2026,12,15))

    def test_cancellation_requires_matching_verified_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p,r,e,s,d=[root/x for x in ("predictions","results","existing","staging","deadlines")]
            p.mkdir();d.mkdir()
            date="2026-12-06";stamp="20261206"
            (p/(stamp+".json")).write_text(json.dumps(dict(date=date,predictions=[dict(date=date,venue=22,race=12)])))
            path=d/(stamp+".json")
            schedule=dict(date=date,venues={"22":dict(status="parsed",cancelled_races=[12])})
            path.write_text(json.dumps(schedule))
            report=reconcile(p,r,e,s,dt.date(2026,12,15),deadlines=d)
            self.assertEqual((report["cancelled"],report["unresolved"],report["added"]),(1,0,0))
            schedule["venues"]["22"]["cancellation_check_error"]="network"
            path.write_text(json.dumps(schedule))
            report=reconcile(p,r,e,s,dt.date(2026,12,15),deadlines=d)
            self.assertEqual((report["cancelled"],report["unresolved"]),(0,1))

if __name__=="__main__":unittest.main()
