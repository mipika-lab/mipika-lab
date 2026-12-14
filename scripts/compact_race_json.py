"""Lossless whitespace-only JSON compaction for historical race datasets."""
import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path
from collections import defaultdict

TOKEN = re.compile(rb'"(?:[^"\\]|\\.)*"|[ \t\r\n]+', re.DOTALL)
FOLDERS = ("analysis", "programs", "exhibition", "results")

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result

def invalid_constant(value):
    raise ValueError("invalid JSON constant: " + value)

def compact(raw):
    def parse(value):
        return json.loads(value.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=invalid_constant)
    original = parse(raw)
    candidate = TOKEN.sub(lambda m: m.group() if m.group().startswith(b'"') else b'', raw) + b"\n"
    if parse(candidate) != original:
        raise ValueError("JSON round trip mismatch")
    return candidate if len(candidate) < len(raw) else raw

def run(root, before=None, apply=False):
    root = Path(root)
    savings = defaultdict(int)
    checked = changed = 0
    for folder in FOLDERS:
        for p in sorted((root / "data" / folder).glob("*/*.json")):
            if not re.fullmatch(r"\d{8}", p.parent.name):
                continue
            day = dt.datetime.strptime(p.parent.name, "%Y%m%d").date()
            if before is not None and day >= before:
                continue
            if p.is_symlink() or p.parent.is_symlink():
                raise ValueError("unexpected symlink: " + str(p))
            raw = p.read_bytes()
            candidate = compact(raw)
            checked += 1
            if candidate != raw:
                changed += 1
                savings[folder] += len(raw) - len(candidate)
                if apply:
                    tmp = p.with_name(p.name + ".compact-tmp")
                    with tmp.open("xb") as out:
                        out.write(candidate)
                    os.chmod(tmp, p.stat().st_mode & 0o777)
                    if p.read_bytes() != raw:
                        tmp.unlink()
                        raise RuntimeError("concurrent modification: " + str(p))
                    tmp.replace(p)
    return dict(checked_json=checked, changed_files=changed,
                saved_bytes=sum(savings.values()), saved_by_group=dict(savings), applied=apply)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--before", type=dt.date.fromisoformat)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    report = run(args.root, args.before, args.apply)
    if not report["checked_json"]:
        raise SystemExit("No matching JSON files")
    print(json.dumps(report))
