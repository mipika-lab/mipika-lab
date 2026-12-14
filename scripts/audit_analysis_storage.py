"""Read-only storage experiment: exact content sharing within each race day."""
import hashlib
import json
from pathlib import Path
from collections import Counter
import argparse

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()

def audit(root):
    totals=Counter()
    per_day={}
    for day in sorted(root.iterdir()):
        if not day.is_dir():continue
        pool={}
        counts=Counter()
        fields=Counter()
        for path in sorted(day.glob("??-??.json")):
            original=json.loads(path.read_text(encoding="utf-8"))
            packed={**original,"entries":[]}
            for entry in original["entries"]:
                row={}
                for name,value in entry.items():
                    if not isinstance(value,(dict,list)):
                        row[name]=value
                        continue
                    blob=encode(value)
                    key=hashlib.sha256(blob).hexdigest()
                    if key in pool:
                        assert pool[key]==blob
                        fields[name]+=len(blob)
                        counts["repeated_blocks"]+=1
                    else:
                        pool[key]=blob
                    row[name]={"$ref":key}
                packed["entries"].append(row)
            restored={**packed,"entries":[{name:json.loads(pool[value["$ref"]]) if isinstance(value,dict) and set(value)=={"$ref"} else value for name,value in row.items()} for row in packed["entries"]]}
            assert restored==original, path
            counts["original_bytes"]+=path.stat().st_size
            counts["compact_bytes"]+=len(encode(original))+1
            counts["packed_race_bytes"]+=len(encode(packed))+1
            counts["races"]+=1
        # Each unique block is stored separately, so a browser need not download the whole day.
        counts["shared_block_bytes"]=sum(len(blob)+1 for blob in pool.values())
        counts["unique_blocks"]=len(pool)
        counts["packed_total_bytes"]=counts["packed_race_bytes"]+counts["shared_block_bytes"]
        per_day[day.name]={**counts,"largest_repeated_fields":fields.most_common(12)}
        totals.update(counts)
    assert totals["races"]>0
    return {"totals":dict(totals),"days":per_day,"production_changed":False,
            "limitations":"Byte estimate excludes HTTP and filesystem overhead; block count is not a recommended request count."}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data/analysis"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    report=audit(a.root)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("ANALYSIS_STORAGE",json.dumps(report["totals"]))
