import argparse
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path


def parse(raw, date):
    dt.date.fromisoformat(date)
    text = raw.decode('cp932')
    venue = race = None
    meeting_day = None
    meeting_title = None
    title_pending = False
    records = {}
    for line in text.splitlines():
        norm = unicodedata.normalize('NFKC', line)
        start = re.fullmatch(r'(\d{2})BBGN', norm)
        if start:
            venue = int(start[1]); race = None; meeting_day = None; meeting_title = None; title_pending = False
            if not 1 <= venue <= 24:
                raise ValueError('venue out of range')
            continue
        if re.fullmatch(r'\d{2}BEND', norm):
            venue = race = None
            continue
        if venue is None:
            continue
        label = norm.strip()
        if re.fullmatch(r'\*{3}\s*番組表\s*\*{3}', label):
            title_pending = True
            continue
        if title_pending and label:
            if not re.match(r'^第\s*\d+\s*日', label):
                meeting_title = label
            title_pending = False
        day = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', norm)
        if day and dt.date(*map(int, day.groups())).isoformat() != date:
            raise ValueError('date mismatch')
        meeting = re.match(r'^\s*第\s*(\d+)\s*日\s+\d{4}年', norm)
        if meeting:
            number = int(meeting[1])
            if not 1 <= number <= 15 or (meeting_day is not None and meeting_day != number):
                raise ValueError('invalid meeting day')
            meeting_day = number
        header = re.match(r'^\s*(\d{1,2})R\s+.*締切予定(\d{2}:\d{2})', norm)
        if header:
            race = int(header[1]); key = (venue, race)
            if not 1 <= race <= 12 or key in records:
                raise ValueError('invalid or duplicate race')
            records[key] = dict(schema_version=1, date=date, venue=venue, race=race, deadline=header[2], meeting_day=meeting_day, meeting_title=meeting_title, entries=[])
            continue
        if race is None or not re.match(r'^[1-6] \d{4}', line):
            continue
        if len(line) < 58:
            raise ValueError('short entry')
        e = dict(lane=int(line[0]), registration=line[2:6], name=line[6:10].strip(), age=int(line[10:12]), branch=line[12:14].strip(), weight=int(line[14:16]), grade=line[16:18], national_win=float(line[18:23]), national_top2=float(line[23:29]), local_win=float(line[29:34]), local_top2=float(line[34:40]), motor_number=int(line[40:43]), motor_top2=float(line[43:49]), boat_number=int(line[49:52]), boat_top2=float(line[52:58]), series_results=line[58:70].strip(), early_race=line[70:].strip())
        records[(venue,race)]['entries'].append(e)
    if not records:
        raise ValueError('no races')
    for d in records.values():
        if sorted(e['lane'] for e in d['entries']) != list(range(1,7)):
            raise ValueError(f'incomplete race: {d["venue"]}-{d["race"]}')
    return records


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('date')
    p.add_argument('--output', type=Path, default=Path('data/programs'))
    a = p.parse_args()
    records = parse(a.source.read_bytes(), a.date)
    dest = a.output / a.date.replace('-', '')
    dest.mkdir(parents=True, exist_ok=True)
    for (v,r), d in records.items():
        (dest / f'{v:02}-{r:02}.json').write_text(json.dumps(d, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'{len(records)} races; {sum(len(d["entries"]) for d in records.values())} entries')

if __name__ == '__main__':
    main()
