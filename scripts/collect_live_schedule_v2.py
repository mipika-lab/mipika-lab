"""Collect public race programs for racer 5264; never infer live video status."""
import argparse
import datetime as dt
import json
import os
from resolve_live_video_v2 import resolve
from extract_exhibition_v2 import extract_exhibition
from collect_official_exhibition_v2 import attach
from collect_venue_tide_v2 import attach_tides
from pathlib import Path
from urllib.request import Request,urlopen
from build_live_schedule_v2 import build_live_schedule,JST

def entries_from_program(doc,day):
    stadiums=doc['programs']['stadiums']
    if not isinstance(stadiums,dict) or not stadiums:
        raise ValueError('No verified stadium data')
    entries=[]
    for venue_key,stadium in stadiums.items():
        venue=int(venue_key)
        if not 1<=venue<=24: raise ValueError('Invalid venue')
        races=stadium['races']
        if not isinstance(races,dict) or not races: raise ValueError('Missing race programs')
        for race_key,race in races.items():
            number=int(race_key)
            if not 1<=number<=12 or (race['date'],race['stadium_number'],race['race_number'])!=(day,venue,number):
                raise ValueError('Race identity mismatch')
            racers=race.get('racers')
            if not isinstance(racers,dict) or not racers:
                raise ValueError('Incomplete race program')
            if any(type(r.get('number')) is not int or r['number']<=0 for r in racers.values()):
                raise ValueError('Incomplete racer identity')
            own=[r for r in racers.values() if r['number']==5264]
            if not own: continue
            if len(own)!=1: raise ValueError('Duplicate target racer')
            status='scheduled'
            result=race.get('result') or {}
            if race.get('day_number_source') in ('中止','順延'):
                status='cancelled'
            elif any(type(r.get('place_number')) is int and r['place_number']==1 for r in (result.get('racers') or {}).values()):
                if (result.get('date'),result.get('stadium_number'),result.get('race_number'))!=(day,venue,number):
                    raise ValueError('Result identity mismatch')
                status='finished'
            deadline=None
            if race.get('closed_at'):
                t=dt.datetime.strptime(race['closed_at'],'%Y-%m-%d %H:%M:%S')
                if t.date().isoformat()!=day: raise ValueError('Deadline date mismatch')
                deadline=t.strftime('%H:%M')
            entries.append(dict(racer_id=5264,date=day,venue=venue,race=number,boat=own[0]['entry_number'],status=status,deadline=deadline))
    return entries

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--date',default=dt.datetime.now(JST).date().isoformat())
    parser.add_argument('--output',type=Path,default=Path('live-schedule-preview'))
    args=parser.parse_args()
    day=dt.date.fromisoformat(args.date).isoformat()
    compact=day.replace('-','')
    url=f'https://boatraceopenapi.github.io/api/v1/{day[:4]}/{compact}.json'
    with urlopen(Request(url,headers={'User-Agent':'MipikaLabSchedule/1.0'}),timeout=40) as res:
        doc=json.load(res)
    stamp=dt.datetime.now(JST).isoformat()
    if dt.datetime.now(JST).date().isoformat()!=day:
        raise ValueError('Only current-day snapshot can be published')
    snapshot=build_live_schedule(day,entries_from_program(doc,day),stamp)
    snapshot['source_url']=url
    snapshot['source_note']='Unofficial program API; upstream updates about every ten minutes'
    for race in snapshot['races']:
        if race['status']=='cancelled':
            continue
        try:
            exhibition=extract_exhibition(doc,day,race['venue'],race['race'])
            if exhibition is not None:
                race['exhibition']=exhibition
        except (ValueError,KeyError,TypeError,AttributeError) as error:
            print('Exhibition unavailable:',type(error).__name__)
    if os.environ.get('MIPIKA_OFFICIAL_EXHIBITION')=='1':
        attach(snapshot)
    if os.environ.get('MIPIKA_TIDE_CONTEXT')=='1':
        attach_tides(snapshot)
    if os.environ.get('MIPIKA_ORIGINAL_EXHIBITION_PREVIEW')=='1':
        from collect_original_exhibition_preview_v2 import attach_original_preview
        attach_original_preview(snapshot)
    api_key=os.environ.get('YOUTUBE_API_KEY')
    videos={}
    for race in snapshot['races']:
        if race['status']!='scheduled' or not api_key:
            continue
        venue=race['venue']
        if venue not in videos:
            try:
                videos[venue]=resolve(venue,day,api_key)
            except Exception as error:
                # Never log request URLs containing credentials.
                print('Video lookup unavailable:',type(error).__name__)
                videos[venue]=None
        if videos[venue]:
            race['video']=videos[venue]
    dest=args.output/'data'/'live_v2'/f'{compact}.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(dest)
    print('Verified target entries:',len(snapshot['races']))

if __name__=='__main__':
    main()
