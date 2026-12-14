import argparse
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

def parse(raw, date, rejected=None):
    dt.date.fromisoformat(date)
    venue = None
    current = None
    meeting_day = None
    meeting_title = None
    title_pending = False
    records = {}
    unmatched_rows = {}
    for raw_line in raw.decode('cp932').splitlines():
        line = unicodedata.normalize('NFKC', raw_line).strip()
        m = re.fullmatch(r'(\d{2})KBGN', line)
        if m:
            venue = int(m[1])
            if not 1 <= venue <= 24:
                raise ValueError('invalid venue')
            current = None
            meeting_day = None
            meeting_title = None
            title_pending = False
            continue
        if re.fullmatch(r'\d{2}KEND', line):
            venue = current = None
            continue
        if venue is None:
            continue
        if re.fullmatch(r'\*{3}\s*競走成績\s*\*{3}', line):
            title_pending = True
            continue
        if title_pending and line:
            if not re.match(r'^第\s*\d+\s*日', line):
                meeting_title = line
            title_pending = False
        m = re.search(r'\b(\d{4}/\d{2}/\d{2})\b', line)
        if m and m[1].replace('/', '-') != date:
            raise ValueError('date mismatch')
        meeting = re.match(r'^第\s*(\d+)\s*日\s+\d{4}/\d{2}/\d{2}', line)
        if meeting:
            number = int(meeting[1])
            if not 1 <= number <= 15 or (meeting_day is not None and meeting_day != number):
                raise ValueError("invalid meeting day")
            meeting_day = number
        m = re.match(r'^(\d{1,2})R\s+(.+?)\s+H(\d+)m\s+(\S+)\s+風\s+(\S+)\s+(\d+)m\s+波\s+(\d+)cm$', line)
        if m:
            race = int(m[1])
            key = (venue, race)
            if not 1 <= race <= 12 or key in records:
                raise ValueError('invalid or duplicate race')
            current = dict(schema_version=1,date=date,venue=venue,race=race,title=m[2].strip(),distance=int(m[3]),weather=m[4],wind_direction=m[5],wind_speed=int(m[6]),wave_height=int(m[7]),meeting_day=meeting_day,meeting_title=meeting_title,entries=[])
            records[key] = current
            continue
        if current is None:
            continue
        if 'レースタイム' in line and 'スタートタイミン' in line:
            current['winning_method'] = line.split('レースタイム',1)[1].strip()
            continue
        m = re.match(r'^(\d{2}|[A-Z][A-Z0-9]?|[転落妨欠失不])\s+([1-6])\s+(\d{4})\s+(.+?)\s+(\d+)\s+(\d+)\s+(\d+\.\d+)\s+([1-6])\s+([FL]?)(\d+\.\d+)\s+(.+)$',line)
        if m:
            status,lane,reg,name,motor,boat,exhibition,course,flag,st,race_time=m.groups()
            current['entries'].append(dict(lane=int(lane),registration=reg,name=''.join(name.split()),finish=int(status) if status.isdigit() and 1<=int(status)<=6 else None,finish_status=status,motor_number=int(motor),boat_number=int(boat),exhibition_time=float(exhibition),course=int(course),st=float(st) if not flag else None,start_status=flag or 'normal',start_raw=flag+st,race_time=race_time if re.fullmatch(r'\d+\.\d+\.\d+',race_time) else None))
            continue
        late = re.fullmatch(r'(L[01])\s+([1-6])\s+(\d{4})\s+(.+?)\s+(\d+)\s+(\d+)\s+(\d+\.\d+)\s+(?:([1-6])\s+)?L\s+\.\s+\.\s+\.',line)
        if late:
            status,lane,reg,name,motor,boat,exhibition,course=late.groups()
            current['entries'].append(dict(lane=int(lane),registration=reg,name=''.join(name.split()),finish=None,finish_status=status,motor_number=int(motor),boat_number=int(boat),exhibition_time=float(exhibition),course=int(course) if course else None,st=None,start_status='L',start_raw=None,race_time=None))
            continue
        missing = re.match(r'^(K[0-9])\s+([1-6])\s+(\d{4})\s+(.+?)\s+(\d+)\s+(\d+)\s+K\s+\.\s+K\s+\.\s+\.\s+\.$',line)
        if missing:
            status,lane,reg,name,motor,boat=missing.groups()
            current['entries'].append(dict(lane=int(lane),registration=reg,name=''.join(name.split()),finish=None,finish_status=status,motor_number=int(motor),boat_number=int(boat),exhibition_time=None,course=None,st=None,start_status='absent',start_raw=None,race_time=None))
            continue
        if re.match(r'^(?:\d{2}|[A-Z][A-Z0-9]?|[転落妨欠失不])\s+[1-6]\s+\d{4}\s+', line):
            unmatched_rows.setdefault((venue,current['race']), []).append(line)
        if line == '3連単   不成立' or re.fullmatch(r'3連単\s+不成立',line):
            current['trifecta']=dict(status='not_established',combination=None,payout=None,popularity=None)
            continue
        m = re.match(r'^3連単\s+([1-6]-[1-6]-[1-6])\s+(\d+)\s+人気\s+(\d+)',line)
        if m:
            current['trifecta']=dict(combination=m[1],payout=int(m[2]),popularity=int(m[3]))
    if not records:
        raise ValueError('no results')
    for key, d in list(records.items()):
        reason = None
        if sorted(e['lane'] for e in d['entries']) != list(range(1,7)):
            reason = 'incomplete race'
        elif not d.get('winning_method'):
            reason = 'winning method missing'
        if reason:
            if rejected is None:
                raise ValueError(f'{reason} {key[0]}-{key[1]}')
            rejected.append(dict(date=date,venue=key[0],race=key[1],reason=reason,lanes=[e['lane'] for e in d['entries']],unmatched_rows=unmatched_rows.get(key,[])))
            del records[key]
    if not records:
        raise ValueError('no valid results')
    return records

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('date')
    p.add_argument('--output',type=Path,default=Path('data/results'))
    a=p.parse_args()
    records=parse(a.source.read_bytes(),a.date)
    dest=a.output/a.date.replace('-','')
    dest.mkdir(parents=True,exist_ok=True)
    for (v,r),d in records.items():
        (dest/f'{v:02}-{r:02}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(records)} races; {sum(len(d["entries"]) for d in records.values())} entries')

if __name__=='__main__':
    main()
