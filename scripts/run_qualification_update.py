"""Local one-shot qualification runner. No automatic publication.
Requires independently reviewed inputs and explicit permission for network access.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime
from collect_amagasaki_standings import acquire
from update_qualification_from_results import update_from_results
from build_qualification_feed import JST

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def atomic_write(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,suffix=".tmp")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write("\n")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def run_once(*,root,results,manifest,attestation,review,allow_download=False):
    if not allow_download:
        return "dry_run"
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    lock=root/"qualification.lock"
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        return "locked"
    os.close(fd)
    try:
        state_path=root/"qualification-state.json"
        state=read(state_path) if state_path.exists() else {}
        def collect():
            return read(acquire(root/"standings",True))
        def save(feed):
            target=root/"qualification"/(feed["date"].replace("-","")+".json")
            if target.exists():
                old=read(target)
                if old.get("meeting_id")!=feed["meeting_id"] or datetime.fromisoformat(old["observed_at"])>=datetime.fromisoformat(feed["observed_at"]):
                    raise ValueError("refusing stale or mismatched replacement")
            atomic_write(target,feed)
        try:
            return update_from_results(root=results,manifest=manifest,attestation=attestation,review=review,state=state,now=datetime.now(JST),collect=collect,save=save,clock=lambda:datetime.now(JST))
        finally:
            atomic_write(state_path,state)
    finally:
        lock.unlink()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","attestation","review"):
        p.add_argument(name,type=Path)
    p.add_argument("--root",type=Path,default=Path(".local"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    print(run_once(root=a.root,results=a.results,manifest=read(a.manifest),attestation=read(a.attestation),review=read(a.review),allow_download=a.allow_download))
