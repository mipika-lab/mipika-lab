"""Build a live-view schedule from verified race entries; no video scraping."""
import datetime as dt
from zoneinfo import ZoneInfo

JST=ZoneInfo('Asia/Tokyo')
def build_live_schedule(day, entries, collected_at):
    day=dt.date.fromisoformat(day).isoformat()
    stamp=dt.datetime.fromisoformat(collected_at)
    if stamp.utcoffset() is None or (dt.date.fromisoformat(day)-stamp.astimezone(JST).date()).days not in (0,1):
        raise ValueError('Invalid collection timestamp')
    races=[]
    seen=set()
    for entry in entries:
        if entry.get('racer_id')!=5264 or entry.get('date')!=day:
            continue
        venue,race,boat=(entry.get(k) for k in ('venue','race','boat'))
        if any(type(v) is not int or not 1<=v<=limit for v,limit in ((venue,24),(race,12),(boat,6))):
            raise ValueError('Invalid race identity')
        if entry.get('status') not in ('scheduled','cancelled','finished'):
            raise ValueError('Unknown race status')
        deadline=entry.get('deadline')
        if deadline is not None:
            t=dt.time.fromisoformat(deadline)
            if t.tzinfo is not None or t.second or t.microsecond or len(deadline)!=5:
                raise ValueError('Invalid deadline')
        key=(venue,race)
        if key in seen: raise ValueError('Duplicate race')
        seen.add(key)
        races.append(dict(venue=venue,race=race,boat=boat,status=entry['status'],deadline=deadline,
            official_url=f'https://www.boatrace.jp/owpc/pc/race/racelist?rno={race}&jcd={venue:02d}&hd={day.replace("-","")}',
            video_url=None))
    races.sort(key=lambda r:(r['deadline'] is None,r['deadline'] or '',r['venue'],r['race']))
    return dict(schema_version=1,date=day,racer_id=5264,collected_at=collected_at,races=races)
