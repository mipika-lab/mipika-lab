import unittest
from copy import deepcopy
from resolve_live_video_v2 import CHANNELS,select_video,resolve

DAY='2026-11-30'
def video():
    return {'id':'abcdefghijk','snippet':{'channelId':CHANNELS[13],'liveBroadcastContent':'live','title':'尼崎 レース'},'status':{'embeddable':True,'privacyStatus':'public'},'liveStreamingDetails':{'actualStartTime':'2026-11-30T00:00:00Z'}}

class VideoTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(select_video([video()],13,DAY),dict(provider='youtube',id='abcdefghijk',venue=13,date=DAY,embeddable=True,verified_official=True))
    def test_reject(self):
        cases=[('snippet','channelId','wrong'),('snippet','liveBroadcastContent','none'),('snippet','title','尼崎 トークショー'),('status','embeddable',False),('status','privacyStatus','private'),('liveStreamingDetails','actualStartTime','2026-11-29T00:00:00Z'),('liveStreamingDetails','actualEndTime','2026-11-30T01:00:00Z'),('liveStreamingDetails','actualStartTime',None),('liveStreamingDetails','actualStartTime','invalid')]
        for group,key,value in cases:
            with self.subTest(group=group,key=key,value=value):
                v=video();v[group][key]=value
                self.assertIsNone(select_video([v],13,DAY))
    def test_invalid_id(self):
        v=video();v['id']='../bad'
        self.assertIsNone(select_video([v],13,DAY))
    def test_ambiguous(self):
        a=video();b=deepcopy(a);b['id']='ABCDEFGHIJK'
        self.assertIsNone(select_video([a,b],13,DAY))
    def test_no_key(self):
        self.assertIsNone(resolve(13,DAY,None))
    def test_unknown_venue(self):
        self.assertIsNone(resolve(25,DAY,'dummy'))
    def test_jst_boundary(self):
        v=video();v['liveStreamingDetails']['actualStartTime']='2026-11-29T23:00:00Z'
        self.assertIsNotNone(select_video([v],13,DAY))

if __name__=='__main__':
    unittest.main()
