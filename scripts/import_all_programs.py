"""Import a saved official B archive for every venue in one pass; local only."""
import argparse,json
from pathlib import Path
from datetime import date
from parse_program import parse
from unpack_lzh import unpack_lzh
from collect_results import atomic

def import_programs(raw, day, output):
    date.fromisoformat(day)
    records=parse(raw,day)
    for (v,r),record in records.items():
        atomic(Path(output)/day.replace("-","")/f"{v:02d}-{r:02d}.json",(json.dumps(record,ensure_ascii=False,indent=2)+"\n").encode())
    counts={str(v):sum(k[0]==v for k in records) for v in range(1,25)}
    return {"date":day,"race_counts":counts,"race_total":len(records),"coverage":"archive_only_not_live"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("day",type=date.fromisoformat)
    p.add_argument("--output",type=Path,default=Path(".local/programs"))
    a=p.parse_args()
    raw=unpack_lzh(a.source,a.day.strftime("B%y%m%d.TXT")) if a.source.suffix.lower()==".lzh" else a.source.read_bytes()
    print(json.dumps(import_programs(raw,a.day.isoformat(),a.output),ensure_ascii=False))
