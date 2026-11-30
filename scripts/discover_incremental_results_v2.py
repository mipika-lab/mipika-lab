"""Discover completed target results for a specified JST day, without publishing."""
import argparse,json
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request,urlopen
from backfill_missing_races_preview_v2 import scan
from extract_analysis_targets_v2 import extract
from enrich_analysis_targets_v2 import BASE

def discover(doc,day,known):
    candidates=scan(doc,day,known)
    ready=[];pending=[]
    for row in candidates:
        if row.get('status') in ('matched','matched_special') and row.get('source_racer')==5264:
            ready.append(row)
        else:pending.append(row)
    return dict(date=day,ready=ready,pending=pending)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--date',default=datetime.now(ZoneInfo('Asia/Tokyo')).date().isoformat())
    p.add_argument('--include-previous-day',action='store_true')
    p.add_argument('--output',type=Path,default=Path('incremental-results-review.json'))
    args=p.parse_args()
    today=datetime.now(ZoneInfo('Asia/Tokyo')).date()
    day=datetime.strptime(args.date,'%Y-%m-%d').date()
    if day>today or day<today-timedelta(days=7):raise ValueError('Date outside incremental window')
    base=extract(Path('index.html').read_text(encoding='utf-8'))
    if base['unresolved']:raise ValueError('Unresolved historical identity')
    known={(r['date'],r['venue'],r['race']) for r in base['races']}
    days=[day-timedelta(days=1),day] if args.include_previous_day else [day]
    result=dict(date=day.isoformat(),dates=[d.isoformat() for d in days],ready=[],pending=[])
    for d in days:
        url=f'{BASE}/{d.year}/{d:%Y%m%d}.json'
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabHistory/1.0'}),timeout=30) as res:
            doc=json.load(res)
        batch=discover(doc,d.isoformat(),known)
        for k in ('ready','pending'):result[k].extend(batch[k])
    keys=[(r['date'],r['venue'],r['race']) for k in ('ready','pending') for r in result[k]]
    if len(set(keys))!=len(keys):raise ValueError('Duplicate discovery identity')
    tmp=args.output.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(args.output)
    print('Ready for official review:',len(result['ready']),'Pending:',len(result['pending']))
if __name__=='__main__':main()
