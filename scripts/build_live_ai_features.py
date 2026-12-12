"""Construct target-race features from completed PRIOR days, never target results."""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
from build_ai_training_rows import build_rows,load_cards

class HistoryIndex:
    """One immutable-by-convention index for a single target date."""
    def __init__(self, day, cards):
        from build_ai_training_rows import eligible
        self.day=day
        self.history=collections.defaultdict(list)
        self.motor_history=collections.defaultdict(list)
        self.starts=collections.Counter()
        self.wins=collections.Counter()
        for c in cards:
            prior_day=dt.date.fromisoformat(c["date"])
            if not 0<(day-prior_day).days<=365 or not eligible(c): continue
            for e in c["entries"]:
                self.history[str(e["registration"])].append((prior_day,c["venue"],e))
                self.motor_history[(int(c["venue"]),str(e.get("motor_number")))].append((prior_day,e))
                self.starts[e["lane"]]+=1
                self.wins[e["lane"]]+=int(e["finish"]==1)

def features(program, historical_cards, cycles):
    day=dt.date.fromisoformat(program["date"])
    index=historical_cards if isinstance(historical_cards,HistoryIndex) else HistoryIndex(day,historical_cards)
    if index.day!=day: raise ValueError("History index date mismatch")
    regs={str(e["registration"]) for e in program["entries"]}
    history=index.history
    motor_history=index.motor_history
    rows=[]
    cycle=cycles.get(str(int(program["venue"])))
    cycle=dt.date.fromisoformat(cycle) if cycle else None
    for e in program["entries"]:
        reg=str(e["registration"])
        prior=history.get(reg,())
        recent=[h for h in prior if (day-h[0]).days<=30]
        venue=[h for h in prior if h[1]==program["venue"]]
        lane=[h for h in prior if h[2]["lane"]==e["lane"]]
        motor=[h[1] for h in motor_history.get((int(program["venue"]),str(e.get("motor_number"))),()) if cycle is None or day<cycle or h[0]>=cycle]
        st=[h[2]["st"] for h in prior if h[2].get("start_status")=="normal" and h[2].get("st") is not None and 0<=h[2]["st"]<=1]
        rows.append(dict(date=program["date"],venue=program["venue"],race=program["race"],lane=e["lane"],registration=reg,
            recent_30_starts=len(recent),recent_30_wins=sum(h[2]["finish"]==1 for h in recent),recent_30_top3=sum(h[2]["finish"] in (1,2,3) for h in recent),
            prior_starts=len(prior),prior_wins=sum(h[2]["finish"]==1 for h in prior),prior_st_samples=len(st),
            prior_motor_starts=len(motor),prior_motor_wins=sum(h.get("finish")==1 for h in motor),prior_motor_top3=sum(h.get("finish") in (1,2,3) for h in motor),
            prior_average_st=round(sum(st)/len(st),5) if st else None,prior_top3=sum(h[2]["finish"] in (1,2,3) for h in prior),
            prior_same_venue_starts=len(venue),prior_same_venue_wins=sum(h[2]["finish"]==1 for h in venue),
            prior_same_lane_starts=len(lane),prior_same_lane_wins=sum(h[2]["finish"]==1 for h in lane)))
    if len(rows)!=6 or len(regs)!=6 or sorted(r["lane"] for r in rows)!=list(range(1,7)):
        raise ValueError("Incomplete race features")
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--program",type=Path,required=True)
    p.add_argument("--results",type=Path,default=Path(".local/results"))
    p.add_argument("--cycles",type=Path,default=Path("config/motor-cycles-reviewed-20261202.json"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    program=json.loads(a.program.read_text())
    cycles=json.loads(a.cycles.read_text()) if a.cycles.exists() else {}
    rows=features(program,load_cards(a.results),cycles)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    print(a.output)

if __name__=="__main__":main()
