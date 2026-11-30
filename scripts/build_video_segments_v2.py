"""Validate reviewed exhibition and race segments; no guessed timestamps."""
import re
import datetime as dt

def build_segments(day, venue, race, video, segments):
    day=dt.date.fromisoformat(day).isoformat()
    if type(venue) is not int or not 1<=venue<=24 or type(race) is not int or not 1<=race<=12:
        raise ValueError('Invalid race identity')
    if video.get('provider')!='youtube' or video.get('verified_official') is not True or video.get('embeddable') is not True or video.get('date')!=day or video.get('venue')!=venue:
        raise ValueError('Unverified video')
    vid=video.get('id')
    if not isinstance(vid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):
        raise ValueError('Invalid video ID')
    duration=video.get('duration_seconds')
    if type(duration) is not int or duration<=0:
        raise ValueError('Verified archive duration required')
    out={}
    for s in segments:
        mode=s.get('mode')
        if mode not in ('exhibition','race') or mode in out:
            raise ValueError('Invalid or duplicate segment')
        if (s.get('date'),s.get('venue'),s.get('race'),s.get('video_id'))!=(day,venue,race,vid) or s.get('reviewed') is not True:
            raise ValueError('Segment not verified for target race')
        start,end=s.get('start'),s.get('end')
        if type(start) is not int or type(end) is not int or not 0<=start<end<=duration:
            raise ValueError('Invalid interval')
        out[mode]={'start':start,'end':end,'embed_url':f'https://www.youtube-nocookie.com/embed/{vid}?start={start}&end={end}'}
    if 'exhibition' in out and 'race' in out and out['exhibition']['end']>out['race']['start']:
        raise ValueError('Overlapping or reversed race segments')
    return dict(date=day,venue=venue,race=race,video_id=vid,segments=out)
