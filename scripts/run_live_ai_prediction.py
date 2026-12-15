"""One-shot live prediction from saved official pre-deadline exhibition data."""
import argparse
import datetime as dt
import json
import os
import tempfile
from pathlib import Path
from build_ai_training_rows import load_cards
from build_live_ai_features import features,HistoryIndex
from create_ai_prediction import generate,JST

def prepare_history(day,results_root,cycles_path):
    start=(day-dt.timedelta(days=365)).isoformat()
    cards=load_cards(results_root,start_date=start,end_date=day.isoformat())
    # The default production path uses all retained, date-valid cycle snapshots.
    if cycles_path==Path('config/motor-cycles-reviewed-20261202.json'):
        from select_motor_cycles import select_latest
        cycles=select_latest(day,cycles_path.parent)
    else:
        cycles=json.loads(cycles_path.read_text()) if cycles_path.exists() else {}
    index=HistoryIndex(day,cards)
    return index,cycles,index.wins,index.starts

def run(program_path,snapshot_path,results_root,cycles_path,output_root,now,verified_deadline=None,history_context=None):
    program=json.loads(program_path.read_text())
    snapshot=json.loads(snapshot_path.read_text())
    day=dt.date.fromisoformat(program["date"])
    if now.astimezone(JST).date()!=day:raise ValueError("Only today's live races allowed")
    if verified_deadline is not None:
        if not isinstance(verified_deadline,str): raise ValueError("Verified deadline must be HH:MM")
        # The integrated caller validates the current official deadline feed.
        # Published program times may be superseded by an official schedule change.
        if program.get("deadline") is not None and program["deadline"]!=verified_deadline:
            print("Official deadline updated", program["venue"], program["race"], program["deadline"], verified_deadline, flush=True)
        deadline_text=verified_deadline
    else:
        deadline_text=program["deadline"]
    deadline=dt.datetime.combine(day,dt.time.fromisoformat(deadline_text),JST)
    if not now<deadline:raise ValueError("Race deadline passed")
    observed=dt.datetime.fromisoformat(snapshot["observed_at"])
    if observed.tzinfo is None or observed>now or observed.astimezone(JST).date()!=day:
        raise ValueError("Snapshot observation is future-dated or outside target day")
    if snapshot.get("source")!="official_pre_race":
        raise ValueError("Unverified exhibition source")
    cards,cycles,wins,starts=history_context if history_context is not None else prepare_history(day,results_root,cycles_path)
    rows=features(program,cards,cycles)
    result=generate(program,snapshot,rows,wins,starts,deadline)
    dest=output_root/day.strftime("%Y%m%d")/f'{program["venue"]:02}-{program["race"]:02}.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    # A killed worker must never expose a half-written prediction or overwrite a pick.
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=dest.parent,suffix=".tmp",delete=False) as out:
            tmp=Path(out.name)
            json.dump(result,out,ensure_ascii=False,indent=2)
            out.write("\n")
        os.link(tmp,dest)
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)
    return dest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--program",type=Path,required=True)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--cycles",type=Path,default=Path("config/motor-cycles-reviewed-20261202.json"))
    p.add_argument("--output",type=Path,default=Path(".local/ai-predictions"))
    a=p.parse_args()
    print(run(a.program,a.snapshot,a.results,a.cycles,a.output,dt.datetime.now(JST)))

if __name__=="__main__":main()
