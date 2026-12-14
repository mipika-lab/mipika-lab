"""Build a verified, recent-window selective snapshot in an isolated Pages package."""
import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from selective_analysis_preview import pack,restore,canonical
from preview_analysis_dedup import encode,load

def stage(root,as_of,days):
    root=root.resolve()
    source=root/"data"/"analysis"
    dest=root/"data"/"analysis-selective"
    if not source.is_dir() or dest.exists():raise ValueError("invalid staging root")
    earliest=as_of-dt.timedelta(days=days-1) if days else dt.date.min
    paths=[]
    for p in sorted(source.glob("[0-9]"*8+"/??-??.json")):
        day=dt.date.fromisoformat(p.parent.name)
        if not days or earliest<=day<=as_of+dt.timedelta(days=1):paths.append(p)
    if not paths:return {"files":0,"bytes":0,"legacy_retained":True}
    with tempfile.TemporaryDirectory(dir=root/"data",prefix=".selective-") as temp:
        target=Path(temp)/"output"
        target.mkdir()
        chunks=target/"chunks"
        chunks.mkdir()
        for p in paths:
            doc=load(p.read_bytes())
            day=dt.date.fromisoformat(p.parent.name).isoformat()
            venue,race=map(int,p.stem.split("-"))
            if (doc.get("schema_version"),doc.get("date"),doc.get("venue"),doc.get("race"))!=(1,day,venue,race):raise ValueError("identity "+str(p))
            store={}
            packed=pack(doc,store)
            for key,data in store.items():
                file=chunks/(key+".json")
                if file.exists():
                    if file.read_bytes()!=data:raise ValueError("collision")
                else:file.write_bytes(data)
            file=target/p.parent.name/p.name
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(encode(packed))
            def read(key):
                raw=(chunks/(key+".json")).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=key:raise ValueError("integrity")
                return load(raw)
            if canonical(restore(load(file.read_bytes()),read))!=canonical(doc):raise ValueError("round trip "+str(p))
        report={"files":len(paths),"chunks":len(list(chunks.iterdir())),"bytes":sum(p.stat().st_size for p in target.rglob("*.json")),"legacy_retained":True,"from":earliest.isoformat(),"through":(as_of+dt.timedelta(days=1)).isoformat()}
        os.rename(target,dest)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--days",type=int,default=2,choices=range(0,8))
    p.add_argument("--as-of",type=dt.date.fromisoformat,default=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date())
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    report=stage(a.root,a.as_of,a.days)
    a.report.write_text(json.dumps(report,indent=2))
    print("SELECTIVE_STAGE",json.dumps(report))
