"""Conservative decision for batching routine Git publication, never collection."""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
JST=dt.timezone(dt.timedelta(hours=9))
def due(now,last,paths,day,deadlines,alert_additions=True):
    if last is None or now.timestamp()<last or now.timestamp()-last>=90:return True
    key=day.replace("-","")
    for path in paths:
        # Deadline/cancellation changes, unknown files and entry alerts stay immediate.
        if path==f"data/exhibition-coverage/{key}.json":continue
        if path==f"data/ai-predictions/{key}.json":return True
        if path==f"data/entry-alerts/{key}.json" and not alert_additions:continue
        m=re.fullmatch(r"data/exhibition(?:-equipment|-partial|-recovered)?/"+key+r"/(\d{2})-(\d{2})\.json",path)
        if not m:return True
        venue,race=map(int,m.groups())
        v=deadlines["venues"][str(venue)]
        if v["status"]!="parsed" or v.get("cancellation_check_error"):return True
        value=v["races"][str(race)]
        if not value:return True
        deadline=dt.datetime.fromisoformat(day+"T"+value+":00+09:00")
        if 0<=(deadline-now).total_seconds()<=180:return True
    return False
def main():
    day=sys.argv[1]
    now=dt.datetime.now(JST)
    stamp=Path(subprocess.check_output(["git","rev-parse","--git-path","priority-last-push"],text=True).strip())
    last=float(stamp.read_text()) if stamp.exists() else None
    paths=subprocess.check_output(["git","diff","--cached","--name-only","-z"]).decode().split("\0")
    deadlines=json.loads(Path("data/deadlines/"+day.replace("-","")+".json").read_text())
    alert_path="data/entry-alerts/"+day.replace("-","")+".json"
    additions=True
    if alert_path in paths:
        try:
            old=json.loads(subprocess.check_output(["git","show","HEAD:"+alert_path],stderr=subprocess.DEVNULL))
            new=json.loads(subprocess.check_output(["git","show",":"+alert_path]))
            def identity(row):
                return json.dumps(row,sort_keys=True,ensure_ascii=False)
            additions=bool({identity(r) for r in new["entries"]}-{identity(r) for r in old["entries"]})
        except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError):
            pass
    return 0 if due(now,last,[p for p in paths if p],day,deadlines,additions) else 10
if __name__=="__main__":sys.exit(main())
