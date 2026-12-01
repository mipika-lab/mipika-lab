"""Parse the verified 416-byte racer records; keep historical periods separate."""
import argparse
import json
import re
from pathlib import Path

def parse(raw, period):
    if not re.fullmatch(r"\d{4}", period):
        raise ValueError("period must be the official filename suffix, e.g. 2510")
    entries = {}
    for i, row in enumerate(raw.splitlines(), 1):
        if not row.strip():
            continue
        if len(row) != 416:
            raise ValueError(f"line {i}: expected 416 bytes")
        def field(a,b):
            return row[a:b].decode("cp932").strip()
        reg = field(0,4)
        if not re.fullmatch(r"\d{4}", reg) or reg in entries:
            raise ValueError(f"line {i}: invalid or duplicate registration")
        entries[reg] = dict(registration=reg, name="".join(field(4,20).split()),
                            reading=field(20,35), branch=field(35,39), grade=field(39,41))
    if not entries:
        raise ValueError("empty racer file")
    return dict(schema_version=1, period=period, racers=entries)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("period")
    p.add_argument("--output",type=Path,default=Path("data/racers"))
    a=p.parse_args()
    data=parse(a.source.read_bytes(),a.period)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/f"fan{a.period}.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f'{len(data["racers"])} racer records')

if __name__=="__main__":
    main()
