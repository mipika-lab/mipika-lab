"""Select dated reviewed snapshot; expire rather than silently reuse old cycles."""
import datetime as dt
import json
from pathlib import Path

def select(target, snapshot, as_of, max_age=7):
    if not 0 <= (target-as_of).days <= max_age:
        return {}
    return {str(int(v)): start for v,start in snapshot.items()
            if 1 <= int(v) <= 24 and dt.date.fromisoformat(start) <= target}

def select_latest(target, config, extra=None):
    """Use newest reviewed snapshot per venue, without silently extending freshness."""
    selected={}
    paths=list(config.glob("motor-cycles-reviewed-*.json"))
    if extra is not None:
        paths.extend(extra.glob("motor-cycles-reviewed-*.json"))
    for path in sorted(paths,key=lambda p:p.name):
        stamp=path.stem.rsplit("-",1)[-1]
        as_of=dt.datetime.strptime(stamp,"%Y%m%d").date()
        selected.update(select(target,json.loads(path.read_text()),as_of))
    return selected

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("target", type=dt.date.fromisoformat)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--extra-snapshots",type=Path)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    result=select_latest(a.target,root/"config",a.extra_snapshots)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result)+"\n")
    print("Selected cycle dates:",len(result))
