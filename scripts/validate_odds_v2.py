"""Classify coverage; inferred absent boats are not confirmed withdrawals."""
from itertools import permutations, combinations

def expected_keys(boats):
    boats = sorted(boats)
    def keys(rows):
        return {"-".join(map(str, row)) for row in rows}
    return {
        "trifecta": keys(permutations(boats, 3)),
        "trio": keys(combinations(boats, 3)),
        "exacta": keys(permutations(boats, 2)),
        "quinella": keys(combinations(boats, 2)),
        "quinella_place": keys(combinations(boats, 2)),
        "win": keys((b,) for b in boats),
        "place": keys((b,) for b in boats),
    }

def classify(snapshot, confirmed_withdrawals=()):
    confirmed = set(confirmed_withdrawals)
    if not confirmed <= set(range(1, 7)):
        raise ValueError("Invalid confirmed withdrawals")
    boats = set(range(1, 7)) - confirmed
    expected = expected_keys(boats)
    actual = {k: set(snapshot.get("odds", {}).get(k, {})) for k in expected}
    missing = {k: sorted(expected[k] - actual[k]) for k in expected}
    extra = {k: sorted(actual[k] - expected[k]) for k in expected}
    seen = {int(b) for rows in actual.values() for key in rows for b in key.split("-")}
    inferred = boats - seen
    exact = actual == expected
    pattern = bool(inferred) and len(seen) >= 3 and actual == expected_keys(seen)
    return {
        "status": "complete" if exact else "possible_withdrawal" if pattern else "incomplete",
        "confirmed_withdrawals": sorted(confirmed),
        "inferred_absent_boats": sorted(inferred),
        "missing": missing,
        "unexpected": extra,
    }
