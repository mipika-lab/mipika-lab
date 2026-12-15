"""Compare target-race analysis without exposing individual source data."""
def compare(cached, reference):
    def index(records):
        out={}
        for row in records:
            key=(row["date"],row["venue"],row["race"])
            if key in out:
                raise ValueError("duplicate analysis race")
            out[key]=row
        return out
    a,b=index(cached),index(reference)
    differences=[]
    for key in sorted(a.keys() | b.keys()):
        if key not in a or key not in b:
            differences.append({"race":list(key),"fields":["missing_race"]})
        elif a[key]!=b[key]:
            fields=sorted(k for k in a[key].keys() | b[key].keys() if k not in a[key] or k not in b[key] or a[key][k]!=b[key][k])
            differences.append({"race":list(key),"fields":fields})
    return {"passed":not differences,"cached_races":len(a),"reference_races":len(b),"venues":sorted({k[1] for k in b}),"differences":differences}
