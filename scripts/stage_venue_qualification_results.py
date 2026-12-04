"""Stage verified result-derived standings, isolated from production publication."""
import argparse
import json
from pathlib import Path
from datetime import datetime, date
from aggregate_qualification_results import aggregate
from build_venue_qualification_feed import build_venue_feed, JST

def stage(rules, root, now):
    day=now.astimezone(JST).date().isoformat()
    if rules.get("date")!=day or rules.get("results_verified") is not True:
        raise ValueError("result review missing or stale")
    venue=rules["venue"]
    cards=[]
    for key in rules["completed_race_keys"]:
        d,r=key.split("/")
        date.fromisoformat(d)
        race=int(r)
        if not 1<=race<=12: raise ValueError("invalid race")
        card=json.loads((root/d.replace("-","")/f"{venue:02}-{race:02}.json").read_text())
        if card.get("date")!=d or card.get("race")!=race: raise ValueError("card identity mismatch")
        cards.append(card)
    rows=aggregate(rules,cards,day)
    snapshot=dict(venue=venue,date=day,meeting_id=rules["meeting_id"],complete=True,
                  official_verified=True,observed_at=rules["results_observed_at"],
                  source_url=rules["results_source_url"],rows=rows)
    feed=build_venue_feed(snapshot,rules,now)
    feed["calculation_source"]="official_results"
    return feed

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rules",type=Path,default=Path(".local/qualification-reviewed"))
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--output",type=Path,default=Path(".local/qualification-staged"))
    a=p.parse_args()
    now=datetime.now(JST)
    count=0
    for f in sorted(a.rules.glob("*.json")):
        try:
            rules=json.loads(f.read_text())
            feed=stage(rules,a.results,now)
            dest=a.output/feed["date"].replace("-","")/f'{feed["venue"]:02}.json'
            dest.parent.mkdir(parents=True,exist_ok=True)
            tmp=dest.with_suffix(".tmp")
            tmp.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n")
            tmp.replace(dest)
            count+=1
        except (ValueError,KeyError,OSError,TypeError) as e:
            print(f.name,"skipped",str(e))
    print("Verified feeds staged:",count)
if __name__=="__main__": main()
