"""Read-only source; create reversible analysis bundles in a separate directory."""
import argparse
import hashlib
import json
from pathlib import Path

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError("duplicate key: "+key)
        result[key]=value
    return result

def load(raw):
    return json.loads(raw,object_pairs_hook=unique)

def pack(doc, pool, rows):
    def intern(value, store):
        raw=encode(value)
        key=hashlib.sha256(raw).hexdigest()
        if key in store and store[key]!=raw: raise ValueError("hash collision")
        store[key]=raw
        return key
    out=dict(doc)
    out["entries"]=[]
    for entry in doc["entries"]:
        scalar={}
        refs={}
        for key,value in entry.items():
            if not isinstance(value,(dict,list)) or not value:
                scalar[key]=value
                continue
            if key=="motor_history" and isinstance(value,dict):
                value=dict(value)
                for field in ("usage_history","unverified_usage_history"):
                    if isinstance(value.get(field),list):
                        value[field]=[intern(row,rows) for row in value[field]]
            refs[key]=intern(value,pool)
        out["entries"].append([scalar,refs])
    return out

def restore(doc,pool,rows):
    out=dict(doc)
    out["entries"]=[]
    for scalar,refs in doc["entries"]:
        entry=dict(scalar)
        for key,ref in refs.items():
            value=load(pool[ref])
            if key=="motor_history" and isinstance(value,dict):
                for field in ("usage_history","unverified_usage_history"):
                    if isinstance(value.get(field),list):
                        value[field]=[load(rows[r]) for r in value[field]]
            entry[key]=value
        out["entries"].append(entry)
    return out

def run(source,dest):
    source=source.resolve()
    dest=dest.resolve()
    if dest.exists() or source==dest or source in dest.parents or dest in source.parents:
        raise ValueError("destination must be new and separate")
    dest.mkdir(parents=True)
    report=dict(files=0,original_bytes=0,compact_bytes=0,bundle_bytes=0,days=[])
    for day in sorted(source.iterdir()):
        if not day.is_dir() or len(day.name)!=8 or not day.name.isdigit(): continue
        target=dest/day.name
        target.mkdir()
        pool={}
        rows={}
        packed=[]
        original=compact=0
        for p in sorted(day.glob("??-??.json")):
            raw=p.read_bytes()
            doc=load(raw)
            if doc.get("schema_version")!=1 or not isinstance(doc.get("entries"),list):
                raise ValueError("unexpected schema: "+str(p))
            result=pack(doc,pool,rows)
            # Write and parse the actual wire representation before restoring.
            wire=encode(result)
            rebuilt=restore(load(wire),pool,rows)
            if encode(rebuilt)!=encode(doc):
                # Entry field order can change; compare canonical representation with types preserved.
                canonical=lambda v: json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
                if canonical(rebuilt)!=canonical(doc): raise ValueError("round trip: "+str(p))
            (target/p.name).write_bytes(wire)
            packed.append(p.name)
            original+=len(raw)
            compact+=len(encode(doc))
        if not packed: continue
        for name,store in (("fields.json",pool),("motor-rows.json",rows)):
            # Store actual JSON values, not escaped JSON strings.
            with (target/name).open("wb") as f:
                f.write(b"{")
                for i,(key,raw) in enumerate(store.items()):
                    if i:f.write(b",")
                    f.write(encode(key)+b":"+raw)
                f.write(b"}")
        size=sum(p.stat().st_size for p in target.iterdir())
        report["days"].append(dict(day=day.name,files=len(packed),original_bytes=original,compact_bytes=compact,bundle_bytes=size))
        for k,v in (("files",len(packed)),("original_bytes",original),("compact_bytes",compact),("bundle_bytes",size)):
            report[k]+=v
    if not report["files"]: raise ValueError("no analysis files")
    report["saved_vs_compact_bytes"]=report["compact_bytes"]-report["bundle_bytes"]
    print(json.dumps({k:v for k,v in report.items() if k!="days"}))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    a.report.write_text(json.dumps(run(a.source,a.dest),indent=2),encoding="utf-8")
