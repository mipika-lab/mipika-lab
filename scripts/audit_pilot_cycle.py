"""Summarize local pilot outputs without claiming newly generated data."""
import json
import subprocess
import sys
from pathlib import Path

def main(day):
    key=day.replace("-","")
    def load(path):
        p=Path(path)
        if not p.is_file():return None
        d=json.loads(p.read_text())
        if d.get("date")!=day:raise ValueError("Date mismatch: "+path)
        return d
    deadlines=load(f"data/deadlines/{key}.json")
    coverage=load(f"data/exhibition-coverage/{key}.json")
    ai=load(f"data/ai-predictions/{key}.json")
    alerts=load(f"data/entry-alerts/{key}.json")
    if deadlines is None or coverage is None or alerts is None:
        raise ValueError("Required pilot outputs missing")
    changed=subprocess.check_output(["git","status","--porcelain","--","data"],text=True).splitlines()
    report={"date":day,"parsed_venues":sum(v.get("status")=="parsed" for v in deadlines["venues"].values()),
            "unresolved_missed":sum(v.get("unresolved_missed",0) for v in coverage["venues"].values()),
            "unresolved_entry":sum(v.get("unresolved_entry",0) for v in coverage["venues"].values()),
            "ai_predictions_present":len(ai["predictions"]) if ai else 0,
            "entry_alerts_present":len(alerts["entries"]),
            "local_result_files":len(list(Path(f".local/live-results/{key}").glob("??-??.json"))),
            "result_preview_files":[p.name for p in sorted(Path(f".local/public-preview/data/shared-result-outputs/{key}").glob("*.json"))],
            "local_changes":changed}
    out=Path(".local/pilot-cycle-report.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("PILOT_EVIDENCE",json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main(sys.argv[1])
