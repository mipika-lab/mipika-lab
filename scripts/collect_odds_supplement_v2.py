"""Independent, bounded supplemental collector. Writes only sidecars."""
import argparse
import datetime as dt
import json
import os
import tempfile
from pathlib import Path
from official_zero_odds_v2 import fetch_zero
from odds_lanes_v2 import merge_observation
from validate_odds_v2 import classify

ROOT=Path(__file__).resolve().parents[1]
def capture(snapshot, fetch=fetch_zero):
    if snapshot.get('is_fixed') is not False: return None
    missing={k:v for k,v in classify(snapshot)['missing'].items() if v}
    if not missing: return None
    evidence=fetch(snapshot['date'],snapshot['venue'],snapshot['race'],set(missing))
    return {'original':snapshot,'evidence':evidence}

def write_sidecar(path, doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(doc,f,ensure_ascii=False,allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)

def compose(primary, sidecar):
    if not sidecar.exists(): return primary
    try:
        doc=json.loads(sidecar.read_text())
        result=merge_observation(primary,doc['original'],doc['evidence'])
        return result if result is not None else primary
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return primary

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--date',required=True)
    p.add_argument('--venue',type=int,required=True,choices=range(1,25))
    p.add_argument('--race',type=int,required=True,choices=range(1,13))
    a=p.parse_args()
    day=dt.date.fromisoformat(a.date).strftime('%Y%m%d')
    name=f'{a.venue:02d}-{a.race:02d}.json'
    source=ROOT/'data/odds_v2'/day/name
    snapshot=json.loads(source.read_text())
    if (snapshot['date'],snapshot['venue'],snapshot['race'])!=(a.date,a.venue,a.race):
        raise ValueError('Identity mismatch')
    doc=capture(snapshot)
    if doc is not None:
        write_sidecar(ROOT/'data/odds_supplement_v2'/day/name,doc)
        print('Saved independent observation',name)
if __name__=='__main__': main()
