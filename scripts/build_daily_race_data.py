"""Build local all-venue analysis from saved program/result archives. No network or deployment."""
import argparse
import datetime as dt
import json
from pathlib import Path
from import_all_programs import import_programs
from unpack_lzh import unpack_lzh
from build_analysis import build,read_races
from collect_results import atomic

def run(source,day,root,cycles_path=None):
    root=Path(root)
    source=Path(source)
    cycles={}
    if cycles_path:
        for key,value in json.loads(Path(cycles_path).read_text(encoding="utf-8")).items():
            v=int(key); start=dt.date.fromisoformat(value)
            if not 1<=v<=24 or start>day: raise ValueError("invalid verified motor cycle")
            cycles[v]=start
    raw=unpack_lzh(source,day.strftime("B%y%m%d.TXT")) if source.suffix.lower()==".lzh" else source.read_bytes()
    # Validate inputs before writing any analysis.
    history=list(read_races(root/"results"))
    program_report=import_programs(raw,day.isoformat(),root/"programs")
    programs=list(read_races(root/"programs"))
    records=list(build(programs,history,day,motor_cycles=cycles))
    if len(records)!=program_report["race_total"]: raise ValueError("program/analysis count mismatch; check old local snapshots")
    for d in records:
        dest=root/"analysis"/day.strftime("%Y%m%d")/f'{d["venue"]:02}-{d["race"]:02}.json'
        atomic(dest,(json.dumps(d,ensure_ascii=False,indent=2)+"\n").encode())
    return {"date":day.isoformat(),"programs":program_report,"analysis_races":len(records),"historical_races_before_date":sum(date<day for date,_ in history),"verified_motor_cycle_venues":sorted(cycles),"mode":"local_only","history_completeness":"not_verified"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("day",type=dt.date.fromisoformat)
    p.add_argument("--root",type=Path,default=Path(".local"))
    p.add_argument("--motor-cycles",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.source,a.day,a.root,a.motor_cycles),ensure_ascii=False,indent=2))
