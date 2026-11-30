import argparse
import json
from pathlib import Path
try:
    from .validate_odds_v2 import classify
    from .diagnose_missing_odds_v2 import diagnose
    from .official_zero_odds_v2 import fetch_zero
    from .official_refunds_v2 import fetch_refunds
except ImportError:
    from validate_odds_v2 import classify
    from diagnose_missing_odds_v2 import diagnose
    from official_zero_odds_v2 import fetch_zero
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

def classify_raw_displays(snapshot, result):
    # Only explicit source display tokens are evidence. Null is never zero.
    zero, withdrawn = {}, {}
    for kind, keys in result['missing'].items():
        rejected = snapshot.get('diagnostics', {}).get(kind, {}).get('rejected', {})
        if not isinstance(rejected, dict):
            continue
        token = '0.0-0.0' if kind in ('place','quinella_place') else '0.0'
        zero[kind] = sorted(k for k in keys if rejected.get(k) == token)
        withdrawn[kind] = sorted(k for k in keys if rejected.get(k) == '欠場')
    missing = {k:sorted(set(keys)-set(zero.get(k,[]))-set(withdrawn.get(k,[]))) for k,keys in result['missing'].items()}
    status = result['status']
    if not any(missing.values()) and not any(result['unexpected'].values()):
        status = 'complete'
    return {**result, 'status':status, 'missing':missing,
            'source_zero_displays':zero, 'source_withdrawal_displays':withdrawn}

def check(snapshot, fetch=fetch_refunds, zero_fetch=fetch_zero):
    result = _check(snapshot, fetch)
    if snapshot.get('is_fixed') is False:
        result = classify_raw_displays(snapshot, result)
    kinds = {k for k,v in result['missing'].items() if v}
    if kinds and snapshot.get('is_fixed') is True and result.get('official_check') == 'verified':
        try:
            evidence = zero_fetch(snapshot['date'],int(snapshot['venue']),int(snapshot['race']),kinds)
            zeros = {k:sorted(set(v) & set(result['missing'].get(k,[]))) for k,v in evidence['zero_odds'].items()}
            result['official_zero_odds'] = zeros
            result['zero_sources'] = evidence['sources']
            result['missing'] = {k:sorted(set(v)-set(zeros.get(k,[]))) for k,v in result['missing'].items()}
            if not any(result['missing'].values()) and not any(result['unexpected'].values()):
                result['status'] = 'complete'
        except Exception as error:
            result['zero_check_error'] = str(error)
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
