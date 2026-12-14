"""Compare reversible shared analysis bundles with bounded fetch sizes."""
import argparse
import collections
import gzip
import hashlib
import json
import statistics
from pathlib import Path
from preview_analysis_dedup import encode,load,pack,restore

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def run(source):
    groups=collections.defaultdict(list)
    for path in sorted(source.glob("[0-9]"*8+"/??-??.json")):
        day=path.parent.name
        venue=path.name[:2]
        groups[(day,venue)].append(path)
    if not groups: raise ValueError("no input")
    results={}
    for mode in ("venue-day","venue-week","venue-all"):
        buckets=collections.defaultdict(list)
        for (day,venue),paths in groups.items():
            from datetime import date
            d=date.fromisoformat(day)
            week=d.isocalendar()
            key=(venue,day if mode=="venue-day" else f"{week.year}-{week.week}" if mode=="venue-week" else "all")
            buckets[key].extend(paths)
        counts=collections.Counter()
        requests=[]
        compressed_requests=[]
        for key,paths in sorted(buckets.items()):
            pool,rows={},{}
            records=[]
            for path in paths:
                raw=path.read_bytes()
                doc=load(raw)
                wire=encode(pack(doc,pool,rows))
                records.append((path,wire))
                counts["original_bytes"]+=len(raw)
                counts["compact_bytes"]+=len(encode(doc))
            # Use deterministic integer ids scoped to each bundle to remove 64-byte hashes from wire.
            field_ids={h:i for i,h in enumerate(pool)}
            row_ids={h:i for i,h in enumerate(rows)}
            fields=[]
            for h,raw in pool.items():
                value=load(raw)
                # Only convert lists that were explicitly encoded as motor history.
                # Determine field type through actual entry references below.
                fields.append(value)
            motor_fields=set()
            for _,wire in records:
                for _,refs in load(wire)["entries"]:
                    if "motor_history" in refs: motor_fields.add(refs["motor_history"])
            for h in motor_fields:
                value=fields[field_ids[h]]
                for name in ("usage_history","unverified_usage_history"):
                    if isinstance(value,dict) and isinstance(value.get(name),list):
                        value[name]=[row_ids[r] for r in value[name]]
            row_values=[load(raw) for raw in rows.values()]
            shared=encode({"fields":fields,"rows":row_values})
            actual=load(shared)
            counts["bundle_bytes"]+=len(shared)
            shared_gzip=len(gzip.compress(shared,compresslevel=6,mtime=0))
            counts["gzip_bytes"]+=shared_gzip
            counts["max_shared_bytes"]=max(counts["max_shared_bytes"],len(shared))
            for path,wire in records:
                d=load(wire)
                for _,refs in d["entries"]:
                    for k,h in refs.items(): refs[k]=field_ids[h]
                payload=encode(d)
                restored=load(payload)
                entries=[]
                for scalar,refs in restored["entries"]:
                    entry=dict(scalar)
                    for name,i in refs.items():
                        value=actual["fields"][i]
                        if name=="motor_history" and isinstance(value,dict):
                            value=dict(value)
                            for field in ("usage_history","unverified_usage_history"):
                                if isinstance(value.get(field),list):
                                    value[field]=[actual["rows"][r] for r in value[field]]
                        entry[name]=value
                    entries.append(entry)
                restored["entries"]=entries
                original=load(path.read_bytes())
                if canonical(restored)!=canonical(original):
                    raise ValueError(f"round trip failed: {mode} {path}")
                counts["files"]+=1
                counts["bundle_bytes"]+=len(payload)
                gz=len(gzip.compress(payload,compresslevel=6,mtime=0))
                counts["gzip_bytes"]+=gz
                requests.append(len(shared)+len(payload))
                compressed_requests.append(shared_gzip+gz)
        counts["cold_race_median_bytes"]=int(statistics.median(requests))
        counts["cold_race_max_bytes"]=max(requests)
        counts["cold_race_median_gzip_bytes"]=int(statistics.median(compressed_requests))
        counts["saved_vs_compact_bytes"]=counts["compact_bytes"]-counts["bundle_bytes"]
        results[mode]=dict(counts)
        print("SHARD_COMPARISON",mode,json.dumps(dict(counts)),flush=True)
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    a.report.write_text(json.dumps(run(a.source),indent=2),encoding="utf-8")
