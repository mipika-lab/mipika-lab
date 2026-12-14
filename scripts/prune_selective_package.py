"""Validate every packed entry and omit matching legacy files only in disposable snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
from selective_analysis_preview import restore,canonical
from preview_analysis_dedup import load

def prune(root):
    root=root.resolve()
    if (root/".git").exists() or root.name!="site-preview":
        raise ValueError("requires disposable site-preview snapshot")
    source=root/"data"/"analysis"
    packed=root/"data"/"analysis-selective"
    paths=sorted(source.glob("[0-9]"*8+"/??-??.json"))
    if not paths:raise ValueError("no source analysis")
    def read(key):
        if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):raise ValueError("invalid id")
        raw=(packed/"chunks"/(key+".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=key:raise ValueError("chunk integrity")
        return load(raw)
    for p in paths:
        candidate=packed/p.relative_to(source)
        if canonical(restore(load(candidate.read_bytes()),read))!=canonical(load(p.read_bytes())):
            raise ValueError("mismatch "+str(p))
    old=sum(p.stat().st_size for p in paths)
    new=sum(p.stat().st_size for p in packed.rglob("*.json"))
    if new>=old:raise ValueError("no reduction")
    # Enable packed reader by default ONLY in this generated snapshot.
    loader=root/"analysis-loader.js"
    text=loader.read_text()
    old_switch='new URLSearchParams(root.location.search).get("analysis_preview")==="1"'
    if text.count(old_switch)!=1:raise ValueError("loader switch mismatch")
    loader.write_text(text.replace(old_switch,"true"))
    for p in paths:p.unlink()
    for p in (root/"race-detail.html",root/"motor-detail.html",root/"preview"/"race-detail.html",root/"preview"/"motor-detail.html"):
        if "MipikaAnalysis.read" not in p.read_text():raise ValueError("missing reader "+str(p))
    return {"verified_files":len(paths),"removed_legacy_bytes":old,"packed_bytes":new,"net_saved_bytes":old-new,"package_bytes":sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),"deployment":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    report=prune(a.root)
    a.report.write_text(json.dumps(report,indent=2))
    print("COMPACT_PACKAGE",json.dumps(report))
