import unittest
from extract_video_chapters_v2 import extract_candidates

class ChapterTests(unittest.TestCase):
    def test_split(self):
        rows=extract_candidates('0:00 開始\n10:00 8R 展示\n20:00 8R 本番\n25:00 終了',1800)
        self.assertEqual([(r['race'],r['mode'],r['start'],r['end']) for r in rows],[(8,'exhibition',600,1200),(8,'race',1200,1500)])
        self.assertTrue(all(r['reviewed'] is False for r in rows))
    def test_fullwidth(self):
        rows=extract_candidates('０:００ 開始\n１:００ 第８Ｒ：展示\n２:００ ８Ｒ 本番',240)
        self.assertEqual(len(rows),2)
    def test_hours(self):
        rows=extract_candidates('0:00 開始\n1:00:00 12R 展示\n1:10:00 12R 本番',4800)
        self.assertEqual(rows[0]['start'],3600)
    def test_ambiguous(self):
        self.assertEqual(extract_candidates('0:00 開始\n1:00 8R\n2:00 展示',240),[])
    def test_missing_zero(self):
        self.assertEqual(extract_candidates('0:30 開始\n1:00 8R 展示\n2:00 8R 本番',240),[])
    def test_short(self):
        self.assertEqual(extract_candidates('0:00 開始\n0:05 8R 展示\n2:00 8R 本番',240),[])
    def test_duplicate_label(self):
        with self.assertRaises(ValueError):
            extract_candidates('0:00 開始\n1:00 8R 展示\n2:00 8R 展示',240)
    def test_duplicate_time(self):
        with self.assertRaises(ValueError):
            extract_candidates('0:00 開始\n1:00 8R 展示\n1:00 8R 本番',240)
    def test_reverse(self):
        with self.assertRaises(ValueError):
            extract_candidates('0:00 開始\n1:00 8R 本番\n2:00 8R 展示',240)
    def test_out_of_bounds(self):
        with self.assertRaises(ValueError):
            extract_candidates('0:00 開始\n1:00 8R 展示\n4:00 8R 本番',240)
    def test_bad_seconds(self):
        with self.assertRaises(ValueError):
            extract_candidates('0:00 開始\n1:99 8R 展示\n3:00 8R 本番',240)
    def test_no_chapters(self):
        self.assertEqual(extract_candidates('公式配信です',240),[])

if __name__=='__main__': unittest.main()
