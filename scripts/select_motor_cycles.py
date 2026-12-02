"""Select dated reviewed snapshot; expire rather than silently reuse old cycles."""
import datetime as dt
import json
from pathlib import Path

def select(target, snapshot, as_of, max_age=7):
    if not 0 <= (target-as_of).days <= max_age:
        return {}
    return {str(int(v)): start for v,start in snapshot.items()
            if 1 <= int(v) <= 24 and dt.date.fromisoformat(start) <= target}

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("target", type=dt.date.fromisoformat)
    p.add_argument("--output", type=Path, required=True)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    snapshot=json.loads((root/"config/motor-cycles-reviewed-20261202.json").read_text())
    result=select(a.target,snapshot,dt.date(2026,12,2))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result)+"\n")
    print("Selected cycle dates:",len(result))
