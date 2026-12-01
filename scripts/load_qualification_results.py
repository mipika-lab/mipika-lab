"""Read locally stored official result snapshots for a reviewed qualification schedule.
Produces candidate cumulative totals; does not mark results verified or publish.
"""
import argparse
import json
import re
from pathlib import Path
from datetime import date
from qualification_result_totals import expected_totals

def load_totals(root, manifest):
    venue=manifest["venue"]
    if type(venue) is not int or not 1<=venue<=24:
        raise ValueError("invalid venue")
    schedule=manifest["reviewed_schedule"]
    if not isinstance(schedule,dict) or not schedule:
        raise ValueError("missing schedule")
    races=[]
    for key in sorted(schedule):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}:(?:0[1-9]|1[0-2])",key):
            raise ValueError("invalid race key")
        day,number=key.split(":")
        date.fromisoformat(day)
        path=Path(root)/day.replace("-","")/f"{venue:02d}-{number}.json"
        race=json.loads(path.read_text(encoding="utf-8"))
        if race.get("schema_version")!=1 or race.get("date")!=day or race.get("venue")!=venue or race.get("race")!=int(number):
            raise ValueError("result file identity mismatch")
        races.append(race)
    return expected_totals(meeting_id=manifest["meeting_id"],venue=venue,day=manifest["day"],start=manifest["start"],roster=manifest["roster"],races=races,reviewed_schedule=schedule,reviewed_adjustments=manifest.get("reviewed_adjustments"))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    a=p.parse_args()
    print(json.dumps(load_totals(a.results,json.loads(a.manifest.read_text(encoding="utf-8"))),ensure_ascii=False,indent=2))
