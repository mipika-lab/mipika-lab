"""Convert parsed standings plus independently reviewed meeting metadata.
Local preparation only; no download, publication or assumed eligibility.
"""
from datetime import date, datetime, timedelta, timezone
from qualification_rules import scores_for_remaining
JST=timezone(timedelta(hours=9))

def build_feed(parsed, review, now):
    if now.tzinfo is None: raise ValueError("timezone required")
    today=now.astimezone(JST).date().isoformat()
    if parsed.get("source")!="official_amagasaki_saved_html" or parsed.get("venue")!=13:
        raise ValueError("unexpected source")
    if parsed.get("phase")=="qualification_finished":
        raise ValueError("final qualification data must not become a live feed")
    if review.get("rules_verified") is not True or review.get("complete") is not True or review.get("phase")!="qualification_active":
        raise ValueError("independent meeting review required")
    if parsed.get("data_date")!=today or review.get("date")!=today or review.get("venue")!=13:
        raise ValueError("date or venue mismatch")
    if not isinstance(review.get("meeting_id"),str) or not review["meeting_id"].strip():
        raise ValueError("missing meeting identity")
    if parsed.get("meeting_id")!=review["meeting_id"]:
        raise ValueError("source meeting identity mismatch")
    observed=datetime.fromisoformat(review["observed_at"])
    if observed.tzinfo is None or not 0<=(now-observed).total_seconds()<=300:
        raise ValueError("stale capture")
    rows=parsed["rows"]
    eligibility=review["eligibility"]
    if len({r["registration"] for r in rows})!=len(rows) or set(eligibility)!={str(r["registration"]) for r in rows} or any(type(x) is not bool for x in eligibility.values()):
        raise ValueError("unverified eligibility or roster")
    result=[dict(registration=r["registration"],points=r["points"],starts=r["starts"],excluded=not eligibility[str(r["registration"])]) for r in rows]
    if not any(r["registration"]==5264 and not r["excluded"] for r in result):
        raise ValueError("favorite absent or excluded; no active calculation")
    if not isinstance(review.get("rules"),dict): raise ValueError("reviewed rules required")
    slots,tables=scores_for_remaining(review["rules"],review["meeting_id"],today,review.get("favorite_remaining_race_types"))
    remaining=len(tables)
    if review.get("slots")!=slots or review.get("favorite_remaining")!=remaining or review.get("favorite_score_tables")!=tables:
        raise ValueError("review does not match meeting rules")
    if type(slots) is not int or not 1<=slots<=sum(not r["excluded"] for r in result): raise ValueError("invalid slots")
    if type(remaining) is not int or not 0<=remaining<=4 or not isinstance(tables,list) or len(tables)!=remaining or any(not isinstance(t,list) or len(t)!=6 or any(type(n) is not int or not 0<=n<=99 for n in t) for t in tables):
        raise ValueError("invalid remaining races or scoring rules")
    return dict(schema_version=1,date=today,venue=13,meeting_id=review["meeting_id"],source="official_standings",complete=True,rules_verified=True,observed_at=observed.isoformat(),data_date=parsed["data_date"],slots=slots,rows=result,favorite_remaining=remaining,favorite_score_tables=tables)
