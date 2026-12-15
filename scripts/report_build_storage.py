"""Report logical file bytes and counts without reading file contents."""
import json
import os
import shutil
from pathlib import Path

def measure(root):
    files=0
    size=0
    for folder,dirs,names in os.walk(root,followlinks=False):
        for name in names:
            p=Path(folder)/name
            if p.is_symlink():
                continue
            try:
                size+=p.stat().st_size
                files+=1
            except FileNotFoundError:
                continue
    return {"files":files,"bytes":size}

def report():
    roots=["data",".git",".local/results",".local/k-archives",".local/parsed-archives",".local/racer-summary-cache",".local/analysis"]
    out={root:measure(root) for root in roots}
    temp=os.environ.get("RUNNER_TEMP")
    if temp:
        for name in ("motor-cycle-main","publish-main","fl-incidents","qualification-main"):
            out[name]=measure(Path(temp)/name)
    out["disk_free_bytes"]=shutil.disk_usage(".").free
    return out

if __name__=="__main__":
    print(json.dumps(report(),indent=2))
