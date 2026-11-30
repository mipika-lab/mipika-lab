"""Diagnostic only: null or zero is not proof of no votes."""
def diagnose(snapshot, coverage):
    diagnostics = snapshot.get("diagnostics", {})
    result = {}
    for kind, keys in coverage["missing"].items():
        rejected = diagnostics.get(kind, {}).get("rejected", {})
        if not isinstance(rejected, dict):
            rejected = {}
        entries = {}
        for key in keys:
            if key not in rejected:
                entries[key] = {"status": "missing_raw_key"}
            else:
                value = rejected[key]
                entries[key] = {
                    "status": "raw_null" if value is None else "rejected_raw_value",
                    "raw": value,
                }
        if entries:
            result[kind] = entries
    return result
