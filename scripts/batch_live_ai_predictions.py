"""Generate immutable live AI picks for all verified, pre-deadline snapshots available.

This runner does not download data, invent missing exhibitions, or publish metrics.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from run_live_ai_prediction import run
from create_ai_prediction import JST

def batch(program_dir,snapshot_dir,results,cycles,output,now,deadlines=None):
    stats=dict(created=0,already_exists=0,skipped=0,failed=[])
    verified={}
    if deadlines is not None and deadlines.is_file():
        data=json.loads(deadlines.read_text(encoding="utf-8"))
        stamp=now.astimezone(JST).date().isoformat()
        collected=dt.datetime.fromisoformat(data["collected_at"])
        if data.get("date")!=stamp or collected.tzinfo is None or not 0<=(now-collected).total_seconds()<=300:
            raise ValueError("Official deadline snapshot stale or mismatched")
        for venue,info in data["venues"].items():
            if info.get("status")=="parsed" and not info.get("cancellation_check_error"):
                for race,value in info.get("races",{}).items():
                    if int(race) not in info.get("cancelled_races",[]):
                        verified[(int(venue),int(race))]=value
    for snapshot in sorted(snapshot_dir.glob("??-??.json")):
        program=program_dir/snapshot.name
        dest=output/now.strftime("%Y%m%d")/snapshot.name
        if dest.exists():
            stats["already_exists"]+=1
            continue
        if not program.is_file():
            stats["skipped"]+=1
            continue
        try:
            key=tuple(map(int,snapshot.stem.split("-")))
            if deadlines is not None and key not in verified:
                stats["skipped"]+=1
                continue
            run(program,snapshot,results,cycles,output,now,verified_deadline=verified.get(key))
            stats["created"]+=1
        except (ValueError,KeyError,TypeError,OSError,IndexError) as error:
            stats["failed"].append(dict(race=snapshot.stem,reason=str(error)))
    return stats

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date",type=dt.date.fromisoformat,default=dt.datetime.now(JST).date())
    p.add_argument("--programs",type=Path,default=Path("data/programs"))
    p.add_argument("--snapshots",type=Path,default=Path(".local/exhibition"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--cycles",type=Path,default=Path("config/motor-cycles-reviewed-20261202.json"))
    p.add_argument("--output",type=Path,default=Path(".local/ai-predictions"))
    a=p.parse_args()
    now=dt.datetime.now(JST)
    if a.date!=now.date():p.error("live batch date must be today JST")
    day=a.date.strftime("%Y%m%d")
    stats=batch(a.programs/day,a.snapshots/day,a.results,a.cycles,a.output,now)
    print(json.dumps(stats,ensure_ascii=False,indent=2))
    if stats["failed"]:raise SystemExit(1)

if __name__=="__main__":main()
