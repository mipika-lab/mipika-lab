"""Daily local all-venue build from an already cached official archive."""
import datetime as dt
import json
from pathlib import Path
from collect_daily_programs import acquire
from build_daily_race_data import run
from audit_all_venues import audit
from validate_race_pairs import check
from collect_results import atomic, acquire as acquire_results, unpack
from parse_results import parse as parse_results

def run_today(root=Path(".local"),now=None,allow_download=False):
    root=Path(root)
    day=(now or dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))).astimezone(dt.timezone(dt.timedelta(hours=9))).date()
    source=root/"b-archives"/day.strftime("b%y%m%d.lzh")
    if not source.exists() and not allow_download:
        return {"status":"archive_not_cached","date":day.isoformat()}
    cycles=root/"motor-cycles.json"
    source=acquire(day,root/"b-archives",allow_download)
    yesterday=day-dt.timedelta(days=1)
    cache=root/"k-archives"
    if allow_download:
        acquire_results(yesterday,cache)
    imported=[]
    for p in sorted(cache.glob("k??????.lzh")):
        date=dt.datetime.strptime(p.stem[1:],"%y%m%d").date()
        if date>=day:
            continue
        records=parse_results(unpack(p,date),date.isoformat())
        for (v,r), record in records.items():
            atomic(root/"results"/date.strftime("%Y%m%d")/f"{v:02}-{r:02}.json",
                   (json.dumps(record,ensure_ascii=False,indent=2)+"\n").encode())
        imported.append(date.isoformat())
    report=run(source,day,root,cycles if cycles.exists() else None)
    validation=check(root,day.isoformat())
    coverage=audit(root,day.isoformat())
    result={"status":"local_build_complete" if validation["passed"] else "validation_failed","validation":validation,"build":report,"coverage":coverage,"imported_result_dates":imported}
    atomic(root/"reports"/f"{day:%Y%m%d}.json",(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())
    return result

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true",help="Enable only after confirming official source usage conditions")
    a=p.parse_args()
    print(json.dumps(run_today(allow_download=a.allow_download),ensure_ascii=False))
