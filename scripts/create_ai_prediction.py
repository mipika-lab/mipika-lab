"""Create immutable AI 6+4 predictions from verified pre-deadline exhibition snapshots.

The training rows and lane priors must be generated independently of the target
race outcome. Never load a result card for the target race here.
"""
import argparse
import collections
import datetime as dt
import json
import re
from pathlib import Path
from backtest_ai_trifecta import motor_adjusted_probabilities, select

JST = dt.timezone(dt.timedelta(hours=9))

def exhibition_st(raw):
    if not isinstance(raw, str) or not re.fullmatch(r"\.?[0-9]{2}", raw):
        return None
    value = float(raw if raw.startswith(".") else "0." + raw)
    return value if 0 <= value <= 0.99 else None

def generate(program, snapshot, rows, lane_wins, lane_starts, deadline):
    key = (program["date"], program["venue"], program["race"])
    if (snapshot.get("date"), snapshot.get("venue"), snapshot.get("race")) != key:
        raise ValueError("Snapshot race mismatch")
    if snapshot.get("source") != "official_pre_race":
        raise ValueError("Only actual pre-race snapshots are eligible")
    observed = dt.datetime.fromisoformat(snapshot["observed_at"])
    if observed.tzinfo is None or not observed < deadline:
        raise ValueError("Snapshot must be observed before confirmed deadline")
    if (program["date"], program["venue"], program["race"]) != (rows[0]["date"], rows[0]["venue"], rows[0]["race"]):
        raise ValueError("Training feature race mismatch")
    racers = sorted(program["entries"], key=lambda e: e["lane"])
    features = sorted(rows, key=lambda e: e["lane"])
    exhibition = sorted(snapshot["entries"], key=lambda e: e["lane"])
    if [e["lane"] for e in racers] != list(range(1, 7)) or [e["lane"] for e in exhibition] != list(range(1, 7)) or [e["lane"] for e in features] != list(range(1, 7)):
        raise ValueError("Six complete lanes required")
    if any(str(a["registration"]) != str(b["registration"]) or str(a["registration"]) != str(c["registration"]) for a,b,c in zip(racers,features,exhibition)):
        raise ValueError("Racer identity mismatch")
    probs = motor_adjusted_probabilities(features,lane_wins,lane_starts)
    times = [e.get("exhibition_time") for e in exhibition]
    if all(type(t) in (float,int) and 5 <= t <= 10 for t in times):
        mid = sum(sorted(times)[2:4])/2
        probs = [p * __import__("math").exp(1.5*(mid-t)) for p,t in zip(probs,times)]
    start = snapshot.get("entry") or {}
    sts = start.get("st_by_lane") or {}
    if len(sts) == 6:
        values = [exhibition_st(sts.get(str(i))) for i in range(1,7)]
        if all(v is not None for v in values):
            probs = [p * __import__("math").exp(1.5*(0.16-v)) for p,v in zip(probs,values)]
    total = sum(probs)
    picks = select([p/total for p in probs])
    ranking=sorted(range(6),key=lambda i:probs[i],reverse=True)
    notes=[f"総合評価は{ranking[0]+1}号艇が最上位、{ranking[1]+1}号艇が次点。"]
    if all(type(t) in (float,int) and 5 <= t <= 10 for t in times):
        fastest=min(times)
        notes.append("展示タイム最速："+ "・".join(f"{i+1}号艇" for i,t in enumerate(times) if t==fastest)+f"（{fastest:.2f}）。展示タイムを評価に反映。")
    if len(sts)==6 and all(exhibition_st(sts.get(str(i))) is not None for i in range(1,7)):
        notes.append("展示STも6艇分の評価に反映。")
    return dict(explanation=" ".join(notes),date=key[0],venue=key[1],race=key[2],model="ai_trifecta_snapshot_v1",
                observed_at=snapshot["observed_at"],deadline=deadline.isoformat(),
                main=picks["main"],upset=picks["upset"],
                features=dict(exhibition_times_used=all(type(t) in (float,int) and 5 <= t <= 10 for t in times),
                              exhibition_st_used=len(sts)==6 and all(exhibition_st(sts.get(str(i))) is not None for i in range(1,7))),
                status="pre_deadline_prediction")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--program",type=Path,required=True)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--training",type=Path,required=True)
    p.add_argument("--deadline",required=True,help="Confirmed local ISO datetime with offset")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    deadline=dt.datetime.fromisoformat(a.deadline)
    if deadline.tzinfo is None: p.error("Timezone-aware deadline required")
    program=json.loads(a.program.read_text())
    snapshot=json.loads(a.snapshot.read_text())
    all_rows=[json.loads(line) for line in a.training.read_text().splitlines() if line.strip()]
    date=program["date"]
    previous=[r for r in all_rows if r["date"]<date]
    by_lane=collections.Counter()
    wins=collections.Counter()
    for row in previous:
        by_lane[row["lane"]]+=1
        wins[row["lane"]]+=row["won"]
    race=[r for r in all_rows if (r["date"],r["venue"],r["race"])==(date,program["venue"],program["race"])]
    if len(race)!=6: raise ValueError("No six pre-race feature rows for target race")
    result=generate(program,snapshot,race,wins,by_lane,deadline)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as out:
        json.dump(result,out,ensure_ascii=False,indent=2)
        out.write("\n")
    print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    main()
