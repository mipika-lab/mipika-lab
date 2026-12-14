"""Prototype selective per-entry immutable analysis chunks, with real wire verification."""
import argparse
import collections
import gzip
import hashlib
import json
import statistics
from pathlib import Path
from preview_analysis_dedup import encode,load

def canonical(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def chunk(v,store):
    raw=encode(v)
    key=hashlib.sha256(raw).hexdigest()
    if key in store and store[key]!=raw: raise ValueError("hash collision")
    store[key]=raw
    return key

def pack(doc,store):
    result=dict(doc)
    result["entries"]=[]
    for e in doc["entries"]:
        scalar={k:v for k,v in e.items() if not isinstance(v,(dict,list))}
        stats={k:v for k,v in e.items() if isinstance(v,(dict,list)) and k!="motor_history"}
        motor=e.get("motor_history")
        refs={}
        if stats: refs["stats"]=chunk(stats,store)
        if isinstance(motor,(dict,list)): refs["motor"]=chunk(motor,store)
        result["entries"].append([scalar,refs])
    return result

def restore(doc,read):
    result=dict(doc)
    result["entries"]=[]
    for scalar,refs in doc["entries"]:
        e=dict(scalar)
        if "stats" in refs:e.update(read(refs["stats"]))
        if "motor" in refs:e["motor_history"]=read(refs["motor"])
        result["entries"].append(e)
    return result

def run(source,dest):
    if dest.exists():raise ValueError("destination already exists")
    dest.mkdir(parents=True)
    pool=dest/"chunks"
    pool.mkdir()
    counts=collections.Counter()
    cold=[]
    warm=[]
    fetches=[]
    sizes={}
    gz_sizes={}
    cached=set()
    previous=None
    for p in sorted(source.glob("[0-9]"*8+"/??-??.json")):
        raw=p.read_bytes()
        doc=load(raw)
        if doc.get("schema_version")!=1:raise ValueError("schema")
        store={}
        packed=pack(doc,store)
        for key,data in store.items():
            if key not in sizes:
                (pool/(key+".json")).write_bytes(data)
                sizes[key]=len(data)
                gz_sizes[key]=len(gzip.compress(data,compresslevel=6,mtime=0))
        target=dest/p.parent.name/p.name
        target.parent.mkdir(exist_ok=True)
        wire=encode(packed)
        target.write_bytes(wire)
        actual=load(target.read_bytes())
        def read(key):
            data=(pool/(key+".json")).read_bytes()
            if hashlib.sha256(data).hexdigest()!=key:raise ValueError("chunk corruption")
            return load(data)
        if canonical(restore(actual,read))!=canonical(doc):raise ValueError("round trip "+str(p))
        used={key for _,refs in actual["entries"] for key in refs.values()}
        base=len(gzip.compress(wire,compresslevel=6,mtime=0))
        cold.append(base+sum(gz_sizes[k] for k in used))
        group=(p.parent.name,p.name[:2])
        if previous!=group:cached.clear()
        warm.append(base+sum(gz_sizes[k] for k in used-cached))
        cached.update(used)
        previous=group
        fetches.append(1+len(used))
        counts["files"]+=1
        counts["original_bytes"]+=len(raw)
        counts["compact_bytes"]+=len(encode(doc))
        counts["manifest_bytes"]+=len(wire)
    if not cold:raise ValueError("no input")
    counts["unique_chunks"]=len(sizes)
    counts["bundle_bytes"]=counts["manifest_bytes"]+sum(sizes.values())
    counts["cold_median_gzip_bytes"]=int(statistics.median(cold))
    counts["cold_max_gzip_bytes"]=max(cold)
    counts["same_venue_day_median_gzip_bytes"]=int(statistics.median(warm))
    counts["max_requests"]=max(fetches)
    counts["median_requests"]=int(statistics.median(fetches))
    report=dict(counts)
    print("SELECTIVE_FETCH",json.dumps(report))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    a.report.write_text(json.dumps(run(a.source,a.dest),indent=2))
