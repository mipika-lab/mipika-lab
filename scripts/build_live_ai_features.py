"""Construct target-race features from completed PRIOR days, never target results."""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
from build_ai_training_rows import build_rows,load_cards

def features(program, historical_cards, cycles):
    day=dt.date.fromisoformat(program["date"])
    cards=[c for c in historical_cards if dt.date.fromisoformat(c["date"])<day]
    # A synthetic target card is used only to derive pre-race history. Its
    # synthetic finishes are never used for fitting or evaluation.
    fake=dict(date=program["date"],venue=program["venue"],race=program["race"],
              entries=[dict(lane=e["lane"],registration=e["registration"],
                            motor_number=e.get("motor_number"),finish=1 if e["lane"]==1 else 2,
                            st=None,start_status=None) for e in program["entries"]])
    rows=[r for r in build_rows(cards+[fake],motor_cycle_starts=cycles)
          if (r["date"],r["venue"],r["race"])==(program["date"],program["venue"],program["race"])]
    if len(rows)!=6:raise ValueError("Incomplete race features")
    for row in rows:
        row.pop("won",None)
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--program",type=Path,required=True)
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--cycles",type=Path,default=Path("config/motor-cycles-reviewed-20261202.json"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    program=json.loads(a.program.read_text())
    cycles=json.loads(a.cycles.read_text()) if a.cycles.exists() else {}
    rows=features(program,load_cards(a.results),cycles)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    print(a.output)

if __name__=="__main__":main()
