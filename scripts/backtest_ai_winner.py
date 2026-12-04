"""Chronological baseline for winner probabilities; no third-party dependencies.

Input: JSONL from build_ai_training_rows.py. This is an auditable baseline,
not a claim of calibrated or profitable betting predictions.
"""
import argparse
import collections
import datetime as dt
import json
import math
from pathlib import Path


def probability_scores(race, lane_wins, lane_starts):
    weights = []
    for row in sorted(race, key=lambda r: r["lane"]):
        lane = int(row["lane"])
        # Shrink each lane's empirical win rate to a uniform prior.
        lane_rate = (lane_wins.get(lane, 0) + 10 / 6) / (lane_starts.get(lane, 0) + 10)
        starts = row["prior_starts"]
        own_rate = (row["prior_wins"] + 5 * lane_rate) / (starts + 5)
        same_starts = row["prior_same_lane_starts"]
        same_rate = (row["prior_same_lane_wins"] + 8 * lane_rate) / (same_starts + 8)
        weights.append(max(1e-9, lane_rate * math.sqrt(max(1e-9, own_rate / lane_rate))
                           * math.sqrt(max(1e-9, same_rate / lane_rate))))
    total = sum(weights)
    return [w / total for w in weights]


def evaluate(rows, train_fraction=0.8):
    races = collections.defaultdict(list)
    for row in rows:
        key = (row["date"], int(row["venue"]), int(row["race"]))
        races[key].append(row)
    valid = []
    for key, entries in sorted(races.items()):
        if len(entries) != 6 or sorted(x["lane"] for x in entries) != list(range(1, 7)):
            continue
        if sum(x["won"] == 1 for x in entries) != 1:
            continue
        valid.append((key, entries))
    dates = sorted({key[0] for key, _ in valid})
    if len(dates) < 2:
        raise ValueError("At least two distinct race dates required")
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between zero and one")
    boundary = max(1, min(len(dates) - 1, int(len(dates) * train_fraction)))
    cutoff = dates[boundary]
    train = [entries for key, entries in valid if key[0] < cutoff]
    test = [entries for key, entries in valid if key[0] >= cutoff]
    if not train or not test:
        raise ValueError("Insufficient valid races for chronological split")
    lane_wins = collections.Counter()
    lane_starts = collections.Counter()
    for race in train:
        for e in race:
            lane = int(e["lane"])
            lane_starts[lane] += 1
            lane_wins[lane] += int(e["won"])
    correct = 0
    logloss = 0.0
    brier = 0.0
    baseline_correct = 0
    baseline_logloss = 0.0
    for race in test:
        entries = sorted(race, key=lambda x: x["lane"])
        probs = probability_scores(entries, lane_wins, lane_starts)
        winner = next(i for i, e in enumerate(entries) if e["won"] == 1)
        best = max(range(6), key=lambda i: probs[i])
        correct += int(best == winner)
        logloss -= math.log(max(1e-12, probs[winner]))
        brier += sum((p - int(i == winner)) ** 2 for i, p in enumerate(probs))
        baseline_correct += int(winner == 0)
        baseline_logloss -= math.log(1 / 6)
    n = len(test)
    return {
        "model": "smoothed_lane_racer_win_baseline_v1",
        "cutoff_test_date": cutoff,
        "training_races": len(train),
        "test_races": n,
        "top1_accuracy": round(correct / n, 6),
        "always_lane1_accuracy": round(baseline_correct / n, 6),
        "log_loss": round(logloss / n, 6),
        "uniform_log_loss": round(baseline_logloss / n, 6),
        "multiclass_brier": round(brier / n, 6),
        "note": "Winner only; no odds, profit, exhibition, actual course or target-race ST.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path(".local/ai-training.jsonl"))
    parser.add_argument("--output", type=Path, default=Path(".local/ai-backtest.json"))
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    result = evaluate(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
