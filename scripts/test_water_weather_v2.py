import unittest
from extract_water_weather_v2 import parse_weather

def fixture(speed='6',race='10',wind='is-wind4',direction='is-direction3'):
    return f'<div class="weather1"><div>水面気象情報 {race}R時点</div><div class="weather1_bodyUnitImage {wind}"></div><div class="weather1_bodyUnitImage {direction}"></div><div>風速 {speed}m</div><div>気温 8.0℃</div><div>水温 11.0℃</div><div>波高 15cm</div></div>'

class WeatherTests(unittest.TestCase):
    def test_complete(self):
        d=parse_weather(fixture())
        self.assertEqual(d['observation_race'],10)
        self.assertEqual(d['wind_speed_mps'],6)
        self.assertEqual(d['air_temperature_c'],8)
        self.assertEqual(d['water_temperature_c'],11)
        self.assertEqual(d['wave_height_cm'],15)
        self.assertEqual(d['wind_icon_code'],'is-wind4')
        self.assertEqual(d['orientation_icon_code'],'is-direction3')
        self.assertIsNone(d['relative_wind'])
    def test_calm(self):self.assertEqual(parse_weather(fixture(speed='0'))['wind_speed_mps'],0)
    def test_decimal(self):self.assertEqual(parse_weather(fixture(speed='2.5'))['wind_speed_mps'],2.5)
    def test_missing(self):self.assertIsNone(parse_weather('<div>風速 6m</div>'))
    def test_invalid_speed(self):
        for s in ('-1','61','--'):
            self.assertIsNone(parse_weather(fixture(speed=s)))
    def test_invalid_race(self):self.assertIsNone(parse_weather(fixture(race='13')))
    def test_ambiguous(self):self.assertIsNone(parse_weather(fixture()+fixture()))
    def test_missing_icon(self):self.assertIsNone(parse_weather(fixture(wind=''))['wind_icon_code'])
    def test_missing_optional(self):self.assertIsNone(parse_weather(fixture().replace('波高 15cm',''))['wave_height_cm'])
    def test_outside_panel(self):self.assertEqual(parse_weather(fixture()+'<div>風速 99m</div>')['wind_speed_mps'],6)
    def test_nested_panel(self):
        with self.assertRaises(ValueError):parse_weather('<div class="weather1">'+fixture()+'</div>')

if __name__=='__main__':unittest.main()
