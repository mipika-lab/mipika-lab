import unittest
from parse_live_deadlines import parse
def fixture(times):
    return '<table><tr><th>レース</th>'+''.join(f'<th><a>{n}R</a></th>' for n in range(1,13))+'</tr><tr><th>締切予定時刻</th>'+''.join(f'<td>{t}</td>' for t in times)+'</tr></table>'
class Tests(unittest.TestCase):
    def test_changed(self):
        times='11:45 12:15 12:47 13:19 13:46 14:13 14:44 15:15 15:45 16:15 16:45 17:18'.split()
        self.assertEqual(parse(fixture(times)),dict(enumerate(times,1)))
    def test_missing(self):
        with self.assertRaises(ValueError): parse(fixture(['12:00']*11))
    def test_unknown(self):
        with self.assertRaises(ValueError): parse(fixture(['12:00']*11+['中止']))
if __name__=='__main__': unittest.main()
