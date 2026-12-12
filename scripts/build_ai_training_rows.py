"""Leakage-safe historical training rows from official result cards.

Only pre-race facts (lane, registration, venue) and prior completed results
are features. Actual course, ST, exhibition, weather and motor performance
from the target race are deliberately excluded.
"""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path


def eligible(card):
    entries = card.get("entries", [])
    lanes = [e.get("lane") for e in entries]
    return (len(entries) == 6 and sorted(lanes) == list(range(1, 7))
            and len({e.get("registration") for e in entries}) == 6
            and all(e.get("registration") for e in entries)
            and sum(e.get("finish") == 1 for e in entries) == 1)


def build_rows(cards, min_history=0, window_days=365, motor_cycle_starts=None):
    """Process days in order; never let same-day outcomes become features."""
    motor_cycle_starts = motor_cycle_starts or {}
    by_day = collections.defaultdict(list)
    for card in cards:
        if eligible(card):
            by_day[dt.date.fromisoformat(card["date"])].append(card)
    history = collections.defaultdict(list)
    motor_history = collections.defaultdict(list)
    for day in sorted(by_day):
        current = sorted(by_day[day], key=lambda c: (int(c["venue"]), int(c["race"])))
        for card in current:
            for e in card["entries"]:
                reg = str(e["registration"])
                prior = [h for h in history[reg] if 0 < (day - h["date"]).days <= window_days]
                recent = [h for h in prior if (day - h["date"]).days <= 30]
                same_venue = [h for h in prior if h["venue"] == card["venue"]]
                same_lane = [h for h in prior if h["lane"] == e["lane"]]
                if len(prior) < min_history:
                    continue
                motor_key = (int(card["venue"]), str(e.get("motor_number")))
                cycle_start = motor_cycle_starts.get(str(int(card["venue"])))
                cycle_start = dt.date.fromisoformat(cycle_start) if cycle_start else None
                motor_prior = [h for h in motor_history[motor_key]
                               if 0 < (day - h["date"]).days <= window_days
                               and (cycle_start is None or day < cycle_start or h["date"] >= cycle_start)]
                prior_st = [h["st"] for h in prior if h.get("st") is not None and 0 <= h["st"] <= 1]
                yield {
                    "date": card["date"], "venue": card["venue"], "race": card["race"],
                    "lane": e["lane"], "registration": reg,
                    "recent_30_starts": len(recent),
                    "recent_30_wins": sum(h["finish"] == 1 for h in recent),
                    "recent_30_top3": sum(h["finish"] in (1, 2, 3) for h in recent),
                    "prior_starts": len(prior),
                    "prior_wins": sum(h["finish"] == 1 for h in prior),
                    "prior_st_samples": len(prior_st),
                    "prior_motor_starts": len(motor_prior),
                    "prior_motor_wins": sum(h["finish"] == 1 for h in motor_prior),
                    "prior_motor_top3": sum(h["finish"] in (1, 2, 3) for h in motor_prior),
                    "prior_average_st": round(sum(prior_st) / len(prior_st), 5) if prior_st else None,
                    "prior_top3": sum(h["finish"] in (1, 2, 3) for h in prior),
                    "prior_same_venue_starts": len(same_venue),
                    "prior_same_venue_wins": sum(h["finish"] == 1 for h in same_venue),
                    "prior_same_lane_starts": len(same_lane),
                    "prior_same_lane_wins": sum(h["finish"] == 1 for h in same_lane),
                    "won": int(e["finish"] == 1),
                }
        # Advance only after every race of the day has been processed.
        for card in current:
            for e in card["entries"]:
                motor_history[(int(card["venue"]), str(e.get("motor_number")))].append({"date": day, "finish": e.get("finish")})
                history[str(e["registration"])].append({
                    "date": day, "venue": card["venue"],
                    "lane": e["lane"], "finish": e.get("finish"),
                    "st": e.get("st") if e.get("start_status") == "normal" else None,
                })


def load_cards(root, start_date=None, end_date=None):
    # Filter directory dates BEFORE opening JSON; end_date is exclusive.
    for directory in sorted(root.glob("????????")):
        if not directory.is_dir(): continue
        if start_date is not None and directory.name < start_date.replace("-", ""): continue
        if end_date is not None and directory.name >= end_date.replace("-", ""): continue
        for path in sorted(directory.glob("??-??.json")):
            try:
                card = json.loads(path.read_text(encoding="utf-8"))
                if path.parent.name == card.get("date", "").replace("-", ""):
                    yield card
            except (ValueError, OSError, TypeError):
                continue


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=Path, default=Path(".local/results"))
    p.add_argument("--output", type=Path, default=Path(".local/ai-training.jsonl"))
    p.add_argument("--min-history", type=int, default=0)
    p.add_argument("--motor-cycles", type=Path, default=Path("config/motor-cycles-reviewed-20261202.json"))
    a = p.parse_args()
    if a.min_history < 0:
        p.error("--min-history must be nonnegative")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    motor_cycles = json.loads(a.motor_cycles.read_text(encoding="utf-8")) if a.motor_cycles.is_file() else {}
    count = 0
    with a.output.open("w", encoding="utf-8") as f:
        for row in build_rows(load_cards(a.results), a.min_history, motor_cycle_starts=motor_cycles):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    print(f"Training rows: {count}; output: {a.output}")
    if not count:
        raise SystemExit("No eligible historical results; no model trained")


if __name__ == "__main__":
    main()
