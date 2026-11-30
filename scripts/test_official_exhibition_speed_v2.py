"""Bounded archived-source benchmark; not a live publication latency test."""
import json
import time
from pathlib import Path
from collect_official_exhibition_v2 import collect

CASES=[('2026-01-04',13,2),('2026-01-06',13,3),('2026-01-23',3,11)]
def main():
    report=[];baseline={};started=time.monotonic()
    try:
        for i in range(4):
            time.sleep(max(0,started+i*60-time.monotonic()))
            cycle=time.monotonic()
            for day,venue,race in CASES:
                t=time.monotonic()
                try:
                    data=collect(day,venue,race)
                    key=(day,venue,race)
                    rows=data['rows']
                    assert len(rows)==6
                    if key in baseline: assert rows==baseline[key], 'Archive values changed'
                    else: baseline[key]=rows
                    item=dict(cycle=i+1,date=day,venue=venue,race=race,status='pass',seconds=round(time.monotonic()-t,3),collected_at=data['collected_at'])
                except Exception as e:
                    item=dict(cycle=i+1,date=day,venue=venue,race=race,status='error',seconds=round(time.monotonic()-t,3),error=str(e))
                report.append(item)
                print(json.dumps(item,ensure_ascii=False),flush=True)
                time.sleep(1)
            elapsed=time.monotonic()-cycle
            print(f'Cycle {i+1}: {elapsed:.3f}s',flush=True)
            assert elapsed<60,'Cycle exceeded 60 seconds'
        assert len(report)==12 and all(r['status']=='pass' for r in report),'Collection failures'
    finally:
        Path('official-exhibition-speed-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
