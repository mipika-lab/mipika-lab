import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import run_odds_delivery_v2 as runner

class DeliveryTests(unittest.TestCase):
    def test_cycle_order_and_real_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'repo'
            dst=Path(tmp)/'web/data'
            day='2026-11-29'
            calls=[]
            def collect(args,**kwargs):
                calls.append(args[1])
                if args[1].endswith('collect_deadlines.py'):
                    p=root/'data/deadlines/20261129.json'
                    d={'date':day,'collected_at':day+'T12:00:00+09:00','venues':{}}
                else:
                    p=root/'data/odds_v2/20261129/13-08.json'
                    d={'schema_version':1,'date':day,'venue':13,'race':8,'checked_at':day+'T12:00:00+09:00','odds':{'win':{'1':{'lower':2,'upper':2}}}}
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(json.dumps(d))
                return subprocess.CompletedProcess(args,0)
            with patch.object(runner,'ROOT',root),patch.object(runner.subprocess,'run',side_effect=collect):
                report=runner.cycle(day,dst)
            self.assertEqual(calls,['scripts/collect_deadlines.py','scripts/collect_odds_v2_all.py'])
            self.assertEqual(report['snapshots'],1)
            self.assertTrue((dst/'odds_v2/20261129/13-08.json').exists())
            self.assertTrue((dst/'deadlines/20261129.json').exists())
    def test_failed_collection_blocks_publish(self):
        with patch.object(runner.subprocess,'run',side_effect=[subprocess.CompletedProcess([],0),subprocess.CompletedProcess([],1)]),patch.object(runner,'publish') as publish:
            with self.assertRaises(RuntimeError): runner.cycle('2026-11-29','unused')
            publish.assert_not_called()
    def test_failed_deadline_blocks_publish(self):
        with patch.object(runner.subprocess,'run',side_effect=subprocess.CalledProcessError(1,[])) as run,patch.object(runner,'publish') as publish:
            with self.assertRaises(subprocess.CalledProcessError): runner.cycle('2026-11-29','unused')
            self.assertEqual(run.call_count,1)
            publish.assert_not_called()
    def test_publish_failure_propagates(self):
        with patch.object(runner.subprocess,'run',return_value=subprocess.CompletedProcess([],0)),patch.object(runner,'publish',side_effect=ValueError('invalid')):
            with self.assertRaises(ValueError): runner.cycle('2026-11-29','unused')

if __name__=='__main__':
    unittest.main()
