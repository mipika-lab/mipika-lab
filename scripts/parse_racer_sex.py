"""Parse official fixed-width racer records (byte layout, not Unicode offsets)."""
import argparse
import json
from pathlib import Path

def parse_racer_sex(raw):
    records = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        if len(line) != 416 or not line[:4].isdigit() or line[48:49] not in (b"1", b"2"):
            raise ValueError("Invalid official racer record")
        registration = line[:4].decode("ascii")
        sex = int(line[48:49])
        if registration in records:
            raise ValueError("Duplicate racer registration")
        records[registration] = sex
    if not records:
        raise ValueError("No racer records")
    return records

def combine_snapshots(snapshots):
    result = {}
    for raw in snapshots:
        for registration, sex in parse_racer_sex(raw).items():
            if registration in result and result[registration] != sex:
                raise ValueError("Conflicting sex code for " + registration)
            result[registration] = sex
    return result

def composition(registrations, roster):
    """Observed roster composition, NOT an official meeting eligibility classification."""
    codes = [roster.get(str(reg)) for reg in registrations]
    if not codes or any(code not in (1, 2) for code in codes):
        return None
    return "women" if set(codes) == {2} else "men" if set(codes) == {1} else "mixed"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path, help="Extracted official fan text files")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    roster = combine_snapshots(path.read_bytes() for path in args.inputs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(roster, sort_keys=True)+"\n", encoding="utf-8")

if __name__ == "__main__":
    main()
