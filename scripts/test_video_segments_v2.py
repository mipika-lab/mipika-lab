import unittest
from build_video_segments_v2 import build_segments
DAY='2026-11-30'
VIDEO=dict(provider='youtube',verified_official=True,embeddable=True,date=DAY,venue=13,id='abcdefghijk',duration_seconds=3600)
def segment(mode,start,end,**kw):
    return dict(dict(mode=mode,start=start,end=end,date=DAY,venue=13,race=8,video_id=VIDEO['id'],reviewed=True),**kw)
class Tests(unittest.TestCase):
    def build(self,*segments,video=VIDEO):
        return build_segments(DAY,13,8,video,segments)
    def test_split(self):
        result=self.build(segment('exhibition',100,300),segment('race',800,1000))
        self.assertEqual(result['segments']['exhibition']['embed_url'],'https://www.youtube-nocookie.com/embed/abcdefghijk?start=100&end=300')
        self.assertEqual(result['segments']['race']['start'],800)
    def test_partial(self):
        self.assertNotIn('race',self.build(segment('exhibition',100,300))['segments'])
    def test_unreviewed(self):
        with self.assertRaises(ValueError): self.build(segment('exhibition',100,300,reviewed=False))
    def test_identity(self):
        with self.assertRaises(ValueError): self.build(segment('race',100,300,race=9))
    def test_overlap(self):
        with self.assertRaises(ValueError): self.build(segment('exhibition',100,300),segment('race',200,400))
    def test_outside(self):
        with self.assertRaises(ValueError): self.build(segment('race',3500,3700))
    def test_no_permission(self):
        with self.assertRaises(ValueError): self.build(segment('race',100,300),video={**VIDEO,'embeddable':False})
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.build(segment('race',100,300),segment('race',400,500))
if __name__=='__main__': unittest.main()
