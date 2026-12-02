"""Conservative meeting classification from observed historical entries.
Observed composition is not an official meeting eligibility classification.
"""
from collections import defaultdict

def meeting_compositions(races, roster, as_of):
    groups=defaultdict(set)
    keys={}
    for day,race in races:
        if day>=as_of:
            continue
        number=race.get("meeting_day")
        title=race.get("meeting_title")
        if type(number) is not int or not 1<=number<=15 or not title:
            continue
        import datetime
        start=day-datetime.timedelta(days=number-1)
        key=(race["venue"],start,title.strip())
        keys[(day,race["venue"],race["race"])]=key
        for entry in race["entries"]:
            sex=roster.get(str(entry["registration"]))
            groups[key].add(sex if sex in (1,2) else None)
    def classify(sexes):
        if {1,2}<=sexes:
            return "mixed"
        return "unknown"
    return {race:classify(groups[key]) for race,key in keys.items()}
