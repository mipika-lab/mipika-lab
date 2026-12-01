"""Bridge reviewed stored results to the qualification update controller.
Review must independently attest the exact cumulative totals, not merely a flag.
No scheduling or public upload.
"""
from load_qualification_results import load_totals
from update_qualification_once import update_once

def update_from_results(*,root,manifest,attestation,review,state,now,collect,save,clock=None):
    candidate=load_totals(root,manifest)
    keys=("meeting_id","date","result_key","cumulative_starts","cumulative_points")
    if attestation.get("reviewed") is not True or not isinstance(attestation.get("source"),str) or not attestation["source"].strip():
        return "unverified_result"
    if any(candidate[k]!=attestation.get(k) for k in keys):
        return "unverified_result"
    if manifest["venue"]!=review.get("venue"):
        return "unverified_result"
    expected=dict(candidate,verified=True)
    return update_once(expected=expected,review=review,state=state,now=now,collect=collect,save=save,clock=clock)
