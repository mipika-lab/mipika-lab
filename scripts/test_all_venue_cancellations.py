import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import collect_deadlines as mod

def result_html(cancelled):
    return '<table>' + ''.join(f'<tr><td>{r}R</td><td>レース中止</td></tr>' for r in cancelled) + '</table>'

def program_html():
    return '<table><tr><th>締切予定時刻</th>' + '<td>12:30</td>' * 12 + '</tr></table>'

class CancellationTest(unittest.TestCase):
    def test_all_24_venues(self):
        requests = []
        def fetch(req, timeout):
            q = parse_qs(urlparse(req.full_url).query)
            v = int(q['jcd'][0])
            result = 'resultlist' in req.full_url
            requests.append((v, result))
            if not result and v in (1, 11, 24):
                raise OSError('program unavailable')
            if result and v == 2:
                raise OSError('result unavailable')
            cancelled = list(range(1,13)) if v in (1,11,24) else list(range(7,13)) if v == 3 else []
            return BytesIO((result_html(cancelled) if result else program_html()).encode())
        with tempfile.TemporaryDirectory() as folder:
            old = os.getcwd()
            try:
                os.chdir(folder)
                with patch.object(mod, 'urlopen', side_effect=fetch), patch.object(mod.time, 'sleep'), patch.object(sys,'argv',['collect_deadlines.py','--date','2026-12-02']):
                    mod.main()
                d=json.loads(Path('data/deadlines/20261202.json').read_text())['venues']
            finally:
                os.chdir(old)
        self.assertEqual(set(d), {str(i) for i in range(1,25)})
        self.assertEqual(set(requests), {(v,kind) for v in range(1,25) for kind in (True,False)})
        for v in ('1','11','24'):
            self.assertEqual(d[v]['status'],'parsed')
            self.assertEqual(d[v]['cancelled_races'],list(range(1,13)))
            self.assertTrue(all(x is None for x in d[v]['races'].values()))
        self.assertEqual(d['3']['cancelled_races'],list(range(7,13)))
        self.assertEqual(d['3']['races']['6'],'12:30')
        self.assertIsNone(d['3']['races']['7'])
        self.assertIn('cancellation_check_error',d['2'])
        self.assertEqual(d['4']['cancelled_races'],[])
        self.assertEqual(d['4']['races']['1'],'12:30')

if __name__ == '__main__':
    unittest.main()
