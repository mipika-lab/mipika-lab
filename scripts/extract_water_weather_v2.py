"""Extract official displayed water-weather observations, not inferred race conditions."""
import re
from html.parser import HTMLParser

class Weather(HTMLParser):
    def __init__(self):
        super().__init__(); self.active=False; self.depth=0; self.text=[]; self.wind=[]; self.orientation=[]
    def handle_starttag(self,tag,attrs):
        classes=dict(attrs).get('class','').split()
        if tag=='div' and 'weather1' in classes:
            if self.active: raise ValueError('Nested weather panel')
            self.active=True;self.depth=1
            return
        if not self.active:return
        if tag=='div':self.depth+=1
        if 'weather1_bodyUnitImage' in classes:
            self.wind.extend(c for c in classes if re.fullmatch(r'is-wind\d+',c))
            self.orientation.extend(c for c in classes if re.fullmatch(r'is-direction\d+',c))
    def handle_endtag(self,tag):
        if self.active and tag=='div':
            self.depth-=1
            if self.depth==0:self.active=False
    def handle_data(self,data):
        if self.active and data.strip():self.text.append(data.strip())

def parse_weather(html, *, result_race=None):
    p=Weather();p.feed(html)
    text=' '.join(p.text)
    observed=re.findall(r'水面気象情報\s*(1[0-2]|[1-9])R時点',text)
    speeds=re.findall(r'風速\s*(\d+(?:\.\d+)?)\s*m(?:/s)?(?=\s|$)',text)
    if result_race is not None:
        if type(result_race) is not int or not 1<=result_race<=12 or observed or text.count('水面気象情報')!=1:
            return None
        observed=[str(result_race)]
    if len(observed)!=1 or len(speeds)!=1:return None
    speed=float(speeds[0])
    if not 0<=speed<=60:return None
    def number(pattern):
        found=re.findall(pattern,text)
        return float(found[0]) if len(found)==1 else None
    return dict(observation_race=int(observed[0]),wind_speed_mps=speed,
        wind_icon_code=p.wind[0] if len(p.wind)==1 else None,
        orientation_icon_code=p.orientation[0] if len(p.orientation)==1 else None,
        relative_wind=None,air_temperature_c=number(r'気温\s*(-?\d+(?:\.\d+)?)℃'),
        water_temperature_c=number(r'水温\s*(-?\d+(?:\.\d+)?)℃'),
        wave_height_cm=number(r'波高\s*(\d+(?:\.\d+)?)cm'),
        source='boatrace.jp')
