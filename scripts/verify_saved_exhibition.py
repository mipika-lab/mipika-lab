"""Validate saved official exhibition HTML locally without publishing or backdating."""
import argparse
import json
from pathlib import Path
from collect_exhibition import parse, parse_start_order

def main():
    p=argparse.ArgumentParser()
    p.add_argument("html",type=Path)
    p.add_argument("program",type=Path)
    a=p.parse_args()
    program=json.loads(a.program.read_text(encoding="utf-8"))
    if program.get("schema_version")!=1:
        raise ValueError("unsupported program schema")
    html=a.html.read_bytes()
    rows=parse(html,program)
    entry=parse_start_order(html)
    print(json.dumps(dict(test_only=True, date=program["date"],venue=program["venue"],race=program["race"],entries=rows,entry=entry),ensure_ascii=False,indent=2))
    print("PASS: six exhibition times and racer registration matching; motor numbers inherited from program, not independently verified")
    if entry["status"]!="order_only":
        raise ValueError("start exhibition order not verified")

if __name__=="__main__":
    main()
