import argparse
import json
from pathlib import Path
try:
    from .validate_odds_v2 import classify
    from .diagnose_missing_odds_v2 import diagnose
    from .official_refunds_v2 import fetch_refunds
except ImportError:
    from validate_odds_v2 import classify
    from diagnose_missing_odds_v2 import diagnose
    from official_refunds_v2 import fetch_refunds

def _check(snapshot, fetch=fetch_refunds):
    result=classify(snapshot)
    if result["status"]=="complete":
        return result
    if snapshot.get("is_fixed") is not True:
        return {**result,"official_check":"not_fixed"}
    try:
        evidence=fetch(snapshot["date"],int(snapshot["venue"]),int(snapshot["race"]))
        return {**classify(snapshot,evidence["refund_boats"]),"official_check":"verified","official_evidence":evidence}
    except Exception as error:
        return {**result,"official_check":"unverified","official_error":str(error)}

def check(snapshot, fetch=fetch_refunds):
    result = _check(snapshot, fetch)
    return {**result, 'missing_diagnostics': diagnose(snapshot, result)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("snapshot",type=Path)
    args=p.parse_args()
    result=check(json.loads(args.snapshot.read_text(encoding="utf-8")))
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result["status"]=="complete" else 1

if __name__=="__main__":
    raise SystemExit(main())
