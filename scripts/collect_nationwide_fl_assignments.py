"""Collect nationwide assignment evidence once per unique racer, without assuming gaps are penalties."""
import argparse
import datetime as dt
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from collect_assignment_preview_v2 import parse
from plan_start_penalty_review import plan

def fetch(row):
    reg=row['registration']
    url=row['assignment_url']
    try:
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabResearch/1.0'}),timeout=20) as res:
            if res.geturl()!=url:raise ValueError('redirect')
            raw=res.read(2000001)
        if len(raw)>2000000:raise ValueError('response too large')
        sections=parse(raw.decode('utf-8'),registration=reg)
        return dict(registration=reg,source_url=url,sections=sections,status='collected',
                    observed_at=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat())
    except Exception as exc:
        return dict(registration=reg,source_url=url,status='unknown',error=str(exc))
    finally:
        time.sleep(1)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('date')
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--output',type=Path,default=Path('.local/fl-assignments.json'))
    a=p.parse_args()
    rows=plan(Path('data/start-penalties'),a.date)['entries']
    # Include the user-confirmed carryover case even while absent from today's cards.
    if not any(r['registration']=='5264' for r in rows):
        rows.insert(0,dict(registration='5264',assignment_url='https://www.boatrace.jp/owpc/pc/data/racersearch/profile?toban=5264'))
    if a.limit:rows=rows[:a.limit]
    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(fetch,rows):
            results.append(row)
            print(row['registration'],row['status'],flush=True)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(dict(date=a.date,entries=results),ensure_ascii=False,indent=2))
    good=sum(r['status']=='collected' for r in results)
    print('Assignment coverage:',good,'/',len(rows),flush=True)
    if not good:raise SystemExit(1)
if __name__=='__main__':main()
