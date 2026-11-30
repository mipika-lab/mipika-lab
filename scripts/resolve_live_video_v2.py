"""Resolve public, embeddable official live streams using YouTube Data API."""
import datetime as dt
import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen
from build_live_schedule_v2 import JST

CHANNELS={13:'UC-vpH4QQKPwsqsbESOfNgZQ'}

def select_video(items,venue,day):
    channel=CHANNELS.get(venue)
    if not channel: return None
    matches=[]
    for item in items:
        snippet=item.get('snippet',{})
        status=item.get('status',{})
        live=item.get('liveStreamingDetails',{})
        vid=item.get('id','')
        if snippet.get('channelId')!=channel or snippet.get('liveBroadcastContent')!='live' or status.get('embeddable') is not True or status.get('privacyStatus')!='public': continue
        if not isinstance(vid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid): continue
        if not live.get('actualStartTime') or live.get('actualEndTime'): continue
        try:
            start=dt.datetime.fromisoformat(live['actualStartTime'].replace('Z','+00:00'))
            if start.utcoffset() is None or start.astimezone(JST).date().isoformat()!=day: continue
        except (ValueError,TypeError): continue
        # Reject ambiguous or unrelated promotional broadcasts.
        if '尼崎' not in snippet.get('title','') or not any(w in snippet.get('title','') for w in ('競走','レース','カップ','杯','選手権','優勝戦')): continue
        matches.append(vid)
    if len(set(matches))!=1: return None
    return dict(provider='youtube',id=matches[0],venue=venue,date=day,embeddable=True,verified_official=True)

def resolve(venue,day,api_key):
    if venue not in CHANNELS or not api_key: return None
    def request(resource,params):
        with urlopen('https://www.googleapis.com/youtube/v3/'+resource+'?'+urlencode({**params,'key':api_key}),timeout=15) as res:
            return json.load(res)
    search=request('search',dict(part='snippet',channelId=CHANNELS[venue],eventType='live',type='video',maxResults=25))
    if search.get('nextPageToken'): return None
    ids=[i.get('id',{}).get('videoId','') for i in search.get('items',[])]
    ids=[i for i in ids if re.fullmatch(r'[A-Za-z0-9_-]{11}',i)]
    if not ids: return None
    data=request('videos',dict(part='snippet,status,liveStreamingDetails',id=','.join(ids)))
    return select_video(data.get('items',[]),venue,day)
