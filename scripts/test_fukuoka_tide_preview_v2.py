"""Test Fukuoka's proposed Hakata reference station without modifying registry."""
import json
from pathlib import Path
from collect_venue_tide_v2 import attach_tides
def main():
    candidate=dict(venue=22,tidal_influence=True,reviewed=True,station='QF',station_name='博多',reference_only=True,evidence_url='https://www.b-race.jp/202607GIII09/fukuoka/guide/',station_source_url='https://www.data.jma.go.jp/kaiyou/db/tide/suisan/suisan.php?stn=QF')
    s=dict(date='2026-11-28',races=[dict(venue=22,race=1,status='scheduled',deadline='12:00'),dict(venue=20,race=1,status='scheduled',deadline='12:00')])
    attach_tides(s,registry=[candidate])
    d=s['races'][0]['tide_context']
    assert d['venue']==22 and d['station_name']=='博多' and d['reference_only'] is True
    assert len(d['samples'])==24 and d['date']==s['date']
    assert 'tide_context' not in s['races'][1]
    Path('fukuoka-tide-preview.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')
    print('24 hourly reference predictions attached; registry unchanged')
if __name__=='__main__':main()
