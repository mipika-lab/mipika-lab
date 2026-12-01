"""Check whether a standings snapshot reflects independently verified cumulative start counts."""
def reflected(parsed, expected):
    if not isinstance(parsed,dict) or not isinstance(expected,dict):
        return False
    if parsed.get("meeting_id")!=expected.get("meeting_id") or not expected.get("meeting_id"):
        return False
    if parsed.get("data_date")!=expected.get("date"):
        return False
    if expected.get("verified") is not True or not expected.get("result_key"):
        return False
    counts=expected.get("cumulative_starts")
    rows=parsed.get("rows")
    if not isinstance(counts,dict) or not counts or not isinstance(rows,list):
        return False
    actual={}
    for row in rows:
        if not isinstance(row,dict): return False
        reg=row.get("registration")
        starts=row.get("starts")
        if type(reg) is not int or type(starts) is not int or starts<0 or str(reg) in actual:
            return False
        actual[str(reg)]=starts
    if any(type(n) is not int or n<0 for n in counts.values()):
        return False
    return actual==counts
