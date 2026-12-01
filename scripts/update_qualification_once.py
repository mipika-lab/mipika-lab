"""One qualification update from a verified result snapshot.
No scheduler or publication. Caller must supply independently verified result and rules.
"""
from datetime import datetime
from qualification_refresh import refresh_due
from qualification_result_sync import reflected
from build_qualification_feed import build_feed

def update_once(*, expected, review, state, now, collect, save, clock=None):
    meeting=expected.get("meeting_id")
    key=expected.get("result_key")
    if expected.get("verified") is not True or expected.get("date")!=review.get("date") or meeting!=review.get("meeting_id"):
        return "unverified_result"
    if not refresh_due(active=review.get("phase")=="qualification_active",meeting_id=meeting,result_key=key,last_success=state.get("last_success"),last_attempt=state.get("last_attempt"),now=now):
        return "not_due"
    state["last_attempt"]={"observed_at":now.isoformat()}
    capture=collect()
    parsed=capture["parsed"]
    if not reflected(parsed,expected):
        return "awaiting_standings"
    # Counts alone cannot prove points or penalties have been reflected.
    points=expected.get("cumulative_points")
    actual={str(r["registration"]):r["points"] for r in parsed["rows"]}
    if not isinstance(points,dict) or any(type(v) is not int for v in points.values()) or points!=actual:
        return "awaiting_verified_points"
    metadata=dict(review,observed_at=capture["observed_at"])
    checked_at=clock() if clock is not None else now
    feed=build_feed(parsed,metadata,checked_at)
    save(feed)
    state["last_success"]={"meeting_id":meeting,"result_key":key,"observed_at":capture["observed_at"]}
    return "updated"
