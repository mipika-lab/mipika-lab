"""Gzip verified immutable chunks only in the disposable release candidate."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

def compress(root):
    root=root.resolve()
    if root.name!="site-preview" or (root/".git").exists():raise ValueError("disposable package required")
    loader=root/"analysis-loader.js"
    text=loader.read_text()
    marker="const compressedChunks=false;"
    if text.count(marker)!=1 or "enabled:()=>true" not in text:raise ValueError("unexpected loader")
    chunks=root/"data"/"analysis-selective"/"chunks"
    files=sorted(chunks.glob("*.json"))
    if not files:raise ValueError("no chunks")
    before=after=0
    for p in files:
        raw=p.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=p.stem:raise ValueError("invalid chunk "+str(p))
        data=gzip.compress(raw,compresslevel=6,mtime=0)
        target=p.with_suffix(".json.gz")
        target.write_bytes(data)
        if gzip.decompress(target.read_bytes())!=raw:raise ValueError("gzip round trip")
        before+=len(raw)
        after+=len(data)
        p.unlink()
    loader.write_text(text.replace(marker,"const compressedChunks=true;"))
    # Change loader cache key only inside this build, so older clients re-fetch it.
    for folder in (root,root/"preview"):
        for name in ("race-detail.html","motor-detail.html"):
            p=folder/name
            s=p.read_text()
            import re
            s,n=re.subn(r'analysis-loader\.js\?v=\d+', 'analysis-loader.js?v=3-gzip',s)
            if n!=1:raise ValueError("loader inclusion "+str(p))
            p.write_text(s)
    total=sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    report={"chunks":len(files),"before_bytes":before,"gzip_bytes":after,"package_bytes":total,"budget_bytes":850000000,"deployment":False}
    print("GZIP_PACKAGE",json.dumps(report))
    if total>report["budget_bytes"]:raise ValueError("package exceeds conservative release budget")
    return report

if __name__=="__main__":
    Path(sys.argv[2]).write_text(json.dumps(compress(Path(sys.argv[1])),indent=2))
