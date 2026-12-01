"""Daily local all-venue build from an already cached official archive."""
import datetime as dt
import json
from pathlib import Path
from collect_daily_programs import acquire
from build_daily_race_data import run
from audit_all_venues import audit
from collect_results import atomic

def run_today(root=Path(".local"),now=None):
    root=Path(root)
    day=(now or dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))).astimezone(dt.timezone(dt.timedelta(hours=9))).date()
    source=root/"b-archives"/day.strftime("b%y%m%d.lzh")
    if not source.exists():
        return {"status":"archive_not_cached","date":day.isoformat()}
    cycles=root/"motor-cycles.json"
    source=acquire(day,root/"b-archives",False)
    report=run(source,day,root,cycles if cycles.exists() else None)
    coverage=audit(root,day.isoformat())
    result={"status":"local_build_complete","build":report,"coverage":coverage}
    atomic(root/"reports"/f"{day:%Y%m%d}.json",(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())
    return result

if __name__=="__main__":
    print(json.dumps(run_today(),ensure_ascii=False))
