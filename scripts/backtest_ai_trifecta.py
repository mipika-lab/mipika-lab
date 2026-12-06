"""Leakage-safe baseline trifecta backtest: rank all 120 orders from pre-race winner scores.

Main: six highest probability orders. Upset: next four distinct orders.
This is a probability-only baseline; it does not model odds or payouts.
"""
import argparse
import collections
import itertools
import math
import json
from pathlib import Path
from backtest_ai_winner import probability_scores
from build_ai_training_rows import load_cards


def select(probs):
    ranked = []
    for order in itertools.permutations(range(6), 3):
        remaining = 1.0
        probability = 1.0
        for lane_index in order:
            probability *= probs[lane_index] / remaining
            remaining -= probs[lane_index]
        ranked.append(("-".join(str(x + 1) for x in order), probability))
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return {"main": [x[0] for x in ranked[:6]], "upset": [x[0] for x in ranked[6:10]]}


def st_adjusted_probabilities(race, lane_wins, lane_starts):
    base = probability_scores(race, lane_wins, lane_starts)
    weights = []
    for p, row in zip(base, race):
        n = row.get('prior_st_samples', 0)
        avg = row.get('prior_average_st')
        if not n or avg is None or not 0 <= avg <= 1:
            weights.append(p)
            continue
        shrink = n / (n + 15)
        weights.append(p * math.exp(3 * shrink * (0.16 - avg)))
    total = sum(weights)
    return [w / total for w in weights]


def motor_adjusted_probabilities(race, lane_wins, lane_starts):
    base = st_adjusted_probabilities(race, lane_wins, lane_starts)
    weights = []
    for p, row in zip(base, race):
        n = row.get("prior_motor_starts", 0)
        wins = row.get("prior_motor_wins", 0)
        top3 = row.get("prior_motor_top3", 0)
        if not n:
            weights.append(p)
            continue
        # Shrink sparse motor histories; this is a fixed heuristic, not fitted to test outcomes.
        strength = ((wins + 3) / (n + 18)) + 0.25 * ((top3 + 9) / (n + 18))
        weights.append(p * math.exp((n / (n + 30)) * 2 * (strength - 0.30)))
    total = sum(weights)
    return [w / total for w in weights]


def recent_form_probabilities(race, lane_wins, lane_starts, strength=1.0):
    base = motor_adjusted_probabilities(race, lane_wins, lane_starts)
    weights = []
    for p, row in zip(base, race):
        n = row.get("recent_30_starts", 0)
        annual = row.get("prior_starts", 0)
        if not n or not annual:
            weights.append(p)
            continue
        annual_rate = row["prior_wins"] / annual
        recent_rate = row["recent_30_wins"] / n
        annual_top3 = row.get("prior_top3", 0) / annual
        recent_top3 = row.get("recent_30_top3", 0) / n
        delta = recent_rate - annual_rate + 0.25 * (recent_top3 - annual_top3)
        weights.append(p * math.exp(strength * n / (n + 15) * delta))
    total = sum(weights)
    return [w / total for w in weights]


def retrospective_exhibition_probabilities(race, lane_wins, lane_starts, exhibition):
    """Exploratory only: archived result-card exhibition; NOT verified pre-cutoff snapshots."""
    base = motor_adjusted_probabilities(race, lane_wins, lane_starts)
    if len(exhibition) != 6 or any(type(x) not in (float, int) or not 5 <= x <= 10 for x in exhibition):
        return None
    median = sorted(exhibition)[2:4]
    center = sum(median) / 2
    weights = [p * math.exp(1.5 * (center - t)) for p, t in zip(base, exhibition)]
    total = sum(weights)
    return [w / total for w in weights]


def evaluate(rows, cards, fraction=0.8):
    by_race = collections.defaultdict(list)
    for row in rows:
        by_race[(row["date"], int(row["venue"]), int(row["race"]))].append(row)
    official = {}
    exhibitions = {}
    for card in cards:
        key = (card.get("date"), int(card.get("venue", 0)), int(card.get("race", 0)))
        entries = sorted(card.get("entries", []), key=lambda e: e.get("lane", 0))
        if [e.get("lane") for e in entries] == list(range(1, 7)):
            exhibitions[key] = [e.get("exhibition_time") for e in entries]
        combo = (card.get("trifecta") or {}).get("combination")
        if isinstance(combo, str) and len(combo.split("-")) == 3:
            official[key] = combo
    valid = [(key, sorted(race, key=lambda x: x["lane"]))
             for key, race in sorted(by_race.items())
             if len(race) == 6 and sorted(x["lane"] for x in race) == list(range(1, 7))
             and sum(x["won"] for x in race) == 1 and key in official]
    dates = sorted({key[0] for key, _ in valid})
    if len(dates) < 2:
        raise ValueError("Need at least two eligible dates")
    boundary = max(1, min(len(dates) - 1, int(len(dates) * fraction)))
    cutoff = dates[boundary]
    train = [race for key, race in valid if key[0] < cutoff]
    test = [(key, race) for key, race in valid if key[0] >= cutoff]
    lane_wins = collections.Counter()
    lane_starts = collections.Counter()
    for race in train:
        for row in race:
            lane = row["lane"]
            lane_starts[lane] += 1
            lane_wins[lane] += row["won"]
    main_hits = upset_hits = 0
    st_main_hits = st_upset_hits = 0
    motor_main_hits = motor_upset_hits = 0
    form_hits = {s: 0 for s in (0.5, 1.0, 2.0)}
    lane_only_hits = 0
    exhibition_st_eligible = exhibition_st_hits = 0
    exhibition_eligible = exhibition_hits = 0
    lane_only_picks = select(probability_scores([dict(lane=i, prior_starts=0, prior_wins=0, prior_same_lane_starts=0, prior_same_lane_wins=0) for i in range(1, 7)], lane_wins, lane_starts))
    for key, race in test:
        picks = select(probability_scores(race, lane_wins, lane_starts))
        st_picks = select(st_adjusted_probabilities(race, lane_wins, lane_starts))
        motor_picks = select(motor_adjusted_probabilities(race, lane_wins, lane_starts))
        combo = official[key]
        for strength in form_hits:
            form_picks = select(recent_form_probabilities(race, lane_wins, lane_starts, strength))
            form_hits[strength] += combo in form_picks["main"] + form_picks["upset"]
        expo_probs = retrospective_exhibition_probabilities(race, lane_wins, lane_starts, exhibitions.get(key, []))
        # Exhibition ST cannot be inferred from race-result ST. It is evaluated
        # only when a separately verified pre-deadline snapshot is supplied.
        if expo_probs is not None:
            exhibition_eligible += 1
            expo_picks = select(expo_probs)
            exhibition_hits += combo in expo_picks["main"] + expo_picks["upset"]
        motor_main_hits += combo in motor_picks["main"]
        motor_upset_hits += combo in motor_picks["upset"]
        st_main_hits += combo in st_picks["main"]
        st_upset_hits += combo in st_picks["upset"]
        main_hits += combo in picks["main"]
        upset_hits += combo in picks["upset"]
        lane_only_hits += combo in lane_only_picks["main"] + lane_only_picks["upset"]
    n = len(test)
    return {"model": "plackett_luce_trifecta_baseline_v1",
            "cutoff_test_date": cutoff, "training_races": len(train), "test_races": n,
            "main_picks": 6, "upset_picks": 4,
            "main_hits": main_hits, "upset_hits": upset_hits,
            "total_hits": main_hits + upset_hits,
            "verified_exhibition_st_races": exhibition_st_eligible,
            "verified_exhibition_st_hits": exhibition_st_hits,
            "retrospective_exhibition_races": exhibition_eligible,
            "retrospective_exhibition_hits": exhibition_hits,
            "retrospective_exhibition_hit_rate": round(exhibition_hits/exhibition_eligible, 6) if exhibition_eligible else None,
            "retrospective_exhibition_warning": "Exploratory result-card exhibition times; historical pre-deadline snapshot availability NOT verified; not a live prediction accuracy claim.",
            "historical_st_motor_10_hits": motor_main_hits + motor_upset_hits,
            "historical_st_motor_10_hit_rate": round((motor_main_hits+motor_upset_hits)/n, 6),
            "recent_form_comparison": {str(s): {"hits": h, "hit_rate": round(h/n, 6)} for s,h in form_hits.items()},
            "motor_difference_vs_st": round((motor_main_hits+motor_upset_hits-st_main_hits-st_upset_hits)/n, 6),
            "historical_st_10_hits": st_main_hits + st_upset_hits,
            "historical_st_10_hit_rate": round((st_main_hits+st_upset_hits)/n, 6),
            "historical_st_difference": round((st_main_hits+st_upset_hits-main_hits-upset_hits)/n, 6),
            "lane_only_10_hits": lane_only_hits,
            "lane_only_10_hit_rate": round(lane_only_hits/n, 6),
            "difference_vs_lane_only": round((main_hits+upset_hits-lane_only_hits)/n, 6),
            "main_hit_rate": round(main_hits/n, 6),
            "upset_hit_rate": round(upset_hits/n, 6),
            "total_hit_rate": round((main_hits+upset_hits)/n, 6),
            "note": "Historical ST and venue motor number history only (prior completed days); reviewed motor exchange dates applied; target-race ST excluded. Historical baseline only; upset means probability ranks 7-10, not odds-based longshots. No future results used as features."}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=Path(".local/ai-training.jsonl"))
    p.add_argument("--results", type=Path, default=Path(".local/results"))
    p.add_argument("--output", type=Path, default=Path(".local/ai-trifecta-backtest.json"))
    a = p.parse_args()
    rows = [json.loads(line) for line in a.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = evaluate(rows, load_cards(a.results))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
