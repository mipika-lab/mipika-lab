"""Prepare a local qualification snapshot from saved official HTML and reviewed rules."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime
from parse_amagasaki_standings import parse_standings
from build_qualification_feed import build_feed,JST

def prepare(html,review,output_root,now):
    parsed=parse_standings(html)
    feed=build_feed(parsed,review,now)
    target=Path(output_root)/"qualification"/(feed["date"].replace("-","")+".json")
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        old=json.loads(target.read_text(encoding="utf-8"))
        if old.get("meeting_id")!=feed["meeting_id"]:
            raise ValueError("existing snapshot belongs to another meeting")
        if datetime.fromisoformat(old["observed_at"])>=datetime.fromisoformat(feed["observed_at"]):
            raise ValueError("snapshot is not newer")
    fd,tmp=tempfile.mkstemp(dir=target.parent,suffix=".tmp")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(feed,f,ensure_ascii=False,indent=2)
            f.write("\n")
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return target

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("html",type=Path)
    p.add_argument("review",type=Path)
    p.add_argument("--output",type=Path,default=Path(".local"))
    a=p.parse_args()
    print(prepare(a.html.read_bytes(),json.loads(a.review.read_text(encoding="utf-8")),a.output,datetime.now(JST)))
