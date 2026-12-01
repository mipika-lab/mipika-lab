"""Offline decision for qualification refresh; no network or scheduling."""
from datetime import datetime

def refresh_due(*, active, meeting_id, result_key, last_success, last_attempt, now):
    if not active or not meeting_id or not result_key or now.tzinfo is None:
        return False
    if last_success and last_success.get("meeting_id")==meeting_id and last_success.get("result_key")==result_key:
        return False
    if last_attempt:
        stamp=datetime.fromisoformat(last_attempt["observed_at"])
        if stamp.tzinfo is None or (now-stamp).total_seconds()<60:
            return False
    return True
