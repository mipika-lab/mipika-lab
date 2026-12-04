"""Match immutable pre-deadline AI selections to official race results.

Predictions are read-only input. Never infer a hit for an unconfirmed race.
"""
import argparse
import json
import re
from pathlib import Path

PICK = re.compile(r"^[1-6]-[1-6]-[1-6]$")


def valid_pick(value):
    return isinstance(value, str) and bool(PICK.fullmatch(value)) and len(set(value.split("-"))) == 3


def judge(prediction, result):
    if (prediction.get("date") != result.get("date")
            or prediction.get("venue") != result.get("venue")
            or prediction.get("race") != result.get("race")):
        raise ValueError("Prediction/result race mismatch")
    main = prediction.get("main", [])
    upset = prediction.get("upset", [])
    if not isinstance(main, list) or not isinstance(upset, list):
        raise ValueError("Picks must be arrays")
    if len(main) > 6 or len(upset) > 4 or any(not valid_pick(p) for p in main + upset):
        raise ValueError("Invalid AI picks")
    if len(set(main + upset)) != len(main + upset):
        raise ValueError("Overlapping AI picks")
    trifecta = result.get("trifecta") or {}
    combination = trifecta.get("combination")
    # A result must explicitly provide a valid established trifecta.
    if not valid_pick(combination) or trifecta.get("status") == "not_established":
        return {"status": "unconfirmed", "hit_group": None, "combination": None,
                "payout": None}
    group = "main" if combination in main else "upset" if combination in upset else None
    return {"status": "confirmed", "hit_group": group,
            "combination": combination, "payout": trifecta.get("payout"),
            "hit": group is not None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("prediction", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    print(json.dumps(judge(json.loads(args.prediction.read_text(encoding="utf-8")),
                           json.loads(args.result.read_text(encoding="utf-8"))),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
