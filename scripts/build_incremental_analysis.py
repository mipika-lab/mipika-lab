"""Build the existing Pages wire format from changed Git blobs only."""
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from preview_analysis_dedup import encode,load
from selective_analysis_preview import pack,restore,canonical

def digest(raw):return hashlib.sha256(raw).hexdigest()

def build(source,root,cache,index):
    dest=root/"data/analysis-selective"
    if root.name!="site-preview" or (root/".git").exists() or dest.exists():raise ValueError("invalid package")
    chunks=dest/"chunks"
    chunks.mkdir(parents=True)
    records=cache/"records"
    stored=cache/"chunks"
    records.mkdir(parents=True,exist_ok=True)
    stored.mkdir(parents=True,exist_ok=True)
    hits=misses=0
    used=set()
    verified={}
    for rel,blob in sorted(index.items()):
        p=Path(rel)
        day=p.parent.name
        venue,race=map(int,p.stem.split("-"))
        identity=(1,day[:4]+"-"+day[4:6]+"-"+day[6:],venue,race)
        def check(doc):
            if (doc.get("schema_version"),doc.get("date"),doc.get("venue"),doc.get("race"))!=identity:raise ValueError("identity "+rel)
        record=records/(blob+".json")
        def cached():
            m=load(record.read_bytes())
            wire=encode(m["manifest"])
            if digest(wire)!=m["manifest_sha"]:raise ValueError("manifest digest")
            check(m["manifest"])
            refs={key for _,fields in m["manifest"]["entries"] for key in fields.values()}
            if refs!=set(m["chunks"]):raise ValueError("chunk coverage")
            for key,sha in m["chunks"].items():
                if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):raise ValueError("chunk key")
                if verified.get(key)!=sha:
                    if digest((stored/(key+".json.gz")).read_bytes())!=sha:raise ValueError("cache corruption")
                    verified[key]=sha
            return m
        try:
            m=cached()
            hits+=1
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            raw=(source/p).read_bytes()
            # Git blob identity binds cached output to the exact committed input.
            if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=blob:raise ValueError("source changed "+rel)
            doc=load(raw)
            check(doc)
            pool={}
            manifest=pack(doc,pool)
            wire=encode(manifest)
            if canonical(restore(load(wire),lambda k:load(pool[k])))!=canonical(doc):raise ValueError("round trip "+rel)
            hashes={}
            for key,data in pool.items():
                if digest(data)!=key:raise ValueError("chunk integrity")
                gz=gzip.compress(data,compresslevel=6,mtime=0)
                if gzip.decompress(gz)!=data:raise ValueError("gzip round trip")
                sha=digest(gz)
                (stored/(key+".json.gz")).write_bytes(gz)
                hashes[key]=sha
                verified[key]=sha
            m={"manifest":manifest,"manifest_sha":digest(wire),"chunks":hashes}
            record.write_bytes(encode(m))
            misses+=1
        target=dest/p
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(encode(m["manifest"]))
        for key in m["chunks"]:
            if key not in used:
                shutil.copyfile(stored/(key+".json.gz"),chunks/(key+".json.gz"))
                used.add(key)
    if not index:raise ValueError("empty index")
    # Retain only current snapshot cache entries; deletions never leak into Pages.
    keep={v+".json" for v in index.values()}
    for p in records.glob("*.json"):
        if p.name not in keep:p.unlink()
    for p in stored.glob("*.json.gz"):
        if p.name[:-8] not in used:p.unlink()
    loader=root/"analysis-loader.js"
    text=loader.read_text()
    switch='new URLSearchParams(root.location.search).get("analysis_preview")==="1"'
    marker="const compressedChunks=false;"
    if text.count(switch)!=1 or text.count(marker)!=1:raise ValueError("loader")
    loader.write_text(text.replace(switch,"true").replace(marker,"const compressedChunks=true;"))
    import re
    for folder in (root,root/"preview"):
        for name in ("race-detail.html","motor-detail.html"):
            p=folder/name
            text=p.read_text()
            if "MipikaAnalysis.read" not in text:raise ValueError("missing reader")
            text,n=re.subn(r'analysis-loader\.js\?v=\d+','analysis-loader.js?v=3-gzip',text)
            if n!=1:raise ValueError("loader inclusion")
            p.write_text(text)
    # The disposable archive still contains legacy files; remove only indexed originals.
    for rel in index:
        p=root/"data/analysis"/rel
        if p.exists():p.unlink()
    total=sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    if total>850000000:raise ValueError("package budget")
    report={"files":len(index),"reused":hits,"rebuilt":misses,"chunks":len(used),"package_bytes":total}
    print("INCREMENTAL_ANALYSIS",json.dumps(report),flush=True)
    return report

def git_index():
    out=subprocess.check_output(["git","ls-tree","-r","-z","HEAD","data/analysis"])
    import re
    index={}
    for line in out.split(b"\0"):
        if not line:continue
        info,path=line.decode().split("\t",1)
        rel=path.removeprefix("data/analysis/")
        if re.fullmatch(r"\d{8}/\d{2}-\d{2}\.json",rel):
            mode,kind,blob=info.split()
            if kind!="blob" or mode!="100644":raise ValueError("unexpected analysis file")
            index[rel]=blob
    return index

if __name__=="__main__":
    root,cache,report=map(Path,sys.argv[1:])
    report.write_text(json.dumps(build(Path("data/analysis"),root,cache,git_index()),indent=2))
