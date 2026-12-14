"""Conservative cleanup inventory. Absence of literal references is not proof of non-use."""
import json
import re
from pathlib import Path
import argparse

def audit(root):
    workflows=sorted((root/".github/workflows").glob("*.yml"))
    sources=[p for p in root.rglob("*") if p.is_file() and p.suffix in {".py",".js",".mjs",".cjs",".html",".yml",".yaml",".md",".sh"} and not any(x in p.parts for x in (".git","node_modules","data"))]
    texts={str(p.relative_to(root)):p.read_text(encoding="utf-8",errors="replace") for p in sources}
    rows=[]
    for p in workflows:
        path=str(p.relative_to(root));content=texts[path]
        # Only trigger keys at the expected on: indentation count as evidence.
        triggers=re.findall(r"^  (workflow_dispatch|workflow_call|workflow_run|schedule|push|pull_request|repository_dispatch):",content,re.M)
        refs=[name for name,body in texts.items() if name!=path and p.name in body]
        rows.append({"path":path,"triggers":triggers,"literal_references":refs,
                     "review_candidate":bool(triggers) and set(triggers)<={"workflow_dispatch","pull_request"} and not refs})
    return {"workflows":rows,"manual_review_candidates":sum(x["review_candidate"] for x in rows),
            "total_workflows":len(rows),"production_changed":False,
            "limitations":"Literal scan only; external dispatch, workflow names, dynamic paths and user manual usage require separate review."}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    report=audit(Path("."))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("LEGACY_INVENTORY",json.dumps({k:v for k,v in report.items() if k!="workflows"}))
