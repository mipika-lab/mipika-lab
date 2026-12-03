"""Synthetic classification tests, independent of third-party datasets."""
def classify(current, pending):
    if pending is None:
        return "unknown"
    if current == 0:
        return "carryover" if pending else "none"
    if pending == 0:
        return "served"
    if pending == current:
        return "pending"
    if pending < current:
        return "partially_served"
    return "carryover_and_current"

if __name__ == "__main__":
    cases = [(0,1,"carryover"),(0,2,"carryover"),(1,0,"served"),(1,1,"pending"),(2,2,"pending"),(2,1,"partially_served"),(2,0,"served"),(1,2,"carryover_and_current"),(0,None,"unknown"),(2,None,"unknown"),(0,0,"none")]
    for current,pending,expected in cases:
        assert classify(current,pending)==expected
    print("11 synthetic F/L classification cases passed")
