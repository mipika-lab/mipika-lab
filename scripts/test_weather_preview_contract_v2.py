import unittest
from build_weather_condition_stats_v2 import summarize
class Contract(unittest.TestCase):
    def row(self,**kw):
        return dict(dict(date='2026-01-04',venue=13,race=2,finish=3,verified=True,weather_observation_verified=True,wind_speed_mps=3,relative_wind=None),**kw)
    def test_unknown_direction_not_inferred(self):
        d=summarize([self.row()])
        self.assertEqual(len(d),1)
        self.assertEqual(d[0]['dimension'],'wind_speed')
    def test_boundaries(self):
        for speed,label in [(0,'0'),(.1,'0–2'),(2.99,'0–2'),(3,'3–5'),(5.99,'3–5'),(6,'6+')]:
            self.assertEqual(summarize([self.row(wind_speed_mps=speed)])[0]['label'],label)
    def test_invalid_values(self):
        for speed in (None,True,-1,61,float('nan'),'3'):
            self.assertEqual(summarize([self.row(wind_speed_mps=speed)]),[])
    def test_unknown_tide(self):
        self.assertEqual(len(summarize([self.row(tide_trend='rising')])),1)
    def test_unverified(self):
        self.assertEqual(summarize([self.row(verified=False)]),[])
    def test_special_finish(self):
        self.assertEqual(summarize([self.row(finish=14)]),[])
if __name__=='__main__':unittest.main()
