"""Capture candidate standings pages for active venues; never publish unparsed data."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

JST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent

def probe(source, output):
    venue = source["venue"]
    url = source.get("standings_url") or source["homepage"]
    row = {"venue": venue, "url": url, "observed_at": dt.datetime.now(JST).isoformat()}
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; MipikaLab research)", "Accept": "text/html"})
        with urlopen(req, timeout=12) as res:
            if urlparse(res.geturl()).hostname.removeprefix("www.") != urlparse(url).hostname.removeprefix("www."):
                raise ValueError("unexpected redirect")
            raw = res.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("response exceeds limit")
            row["final_url"] = res.geturl()
            charset = res.headers.get_content_charset()
        candidates = [charset, "utf-8", "cp932", "euc_jp"]
        decoded = ""
        for enc in candidates:
            if not enc:
                continue
            try:
                decoded = raw.decode(enc)
                break
            except (UnicodeError, LookupError):
                pass
        plain = re.sub(r"<[^>]+>", "", decoded)
        plain = re.sub(r"\s+", "", plain)
        # Toda publishes qualification standings on the final preliminary day.
        # A visible notice is evidence of non-publication, not an HTTP error.
        # Do not infer the qualification day from meeting length.
        if "予選最終日に表示" in plain or "開催中のみ" in plain:
            status = "not_published"
        elif "得点率" in plain:
            status = "candidate_content"
        else:
            status = "needs_discovery"
        (output / f"{venue:02}.html").write_bytes(raw)
        row.update(status=status, sha256=hashlib.sha256(raw).hexdigest())
    except Exception as exc:
        row.update(status="fetch_error", error=str(exc)[:250])
    return row

def main():
    p = argparse.ArgumentParser()
    p.add_argument("date")
    p.add_argument("--programs", type=Path, default=Path(".local/programs"))
    p.add_argument("--output", type=Path, default=Path(".local/qualification-probes"))
    a = p.parse_args()
    day = dt.date.fromisoformat(a.date)
    folder = a.programs / day.strftime("%Y%m%d")
    active = set()
    days = {}
    for f in folder.glob("[0-9][0-9]-[0-9][0-9].json"):
        venue = int(f.stem.split("-")[0])
        active.add(venue)
        try:
            program = json.loads(f.read_text())
            if program.get("date") == a.date and program.get("venue") == venue:
                days.setdefault(venue, set()).add(program.get("meeting_day"))
        except (ValueError, OSError):
            pass
    first_day = {v for v in active if days.get(v) == {1}}
    sources = json.loads((ROOT / "qualification-venue-sources.json").read_text())
    if sorted(s["venue"] for s in sources) != list(range(1,25)):
        raise ValueError("source registry incomplete")
    output = a.output / day.strftime("%Y%m%d")
    output.mkdir(parents=True, exist_ok=True)
    # Official pages describe the current meeting, not necessarily the target
    # program date. Captures remain diagnostic until date and meeting match.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda s: probe(s, output), [s for s in sources if s["venue"] in active]))
    for row in rows:
        row["meeting_day"] = next(iter(days[row["venue"]])) if len(days.get(row["venue"], set())) == 1 else None
        row["expected_unpublished"] = row["status"] == "not_published" or (row["venue"] in first_day and row["status"] != "fetch_error")
        if row["venue"] == 2:
            row["publication_policy"] = "qualification_final_day"
            # Without the actual published table or a reviewed schedule, an
            # empty dynamic shell is unknown rather than a confirmed outage.
            row["publication_check"] = "official_notice" if row["status"] == "not_published" else "requires_verified_table" if row["status"] == "candidate_content" else "unverified"
    report = {"target_date": a.date, "capture_date": dt.datetime.now(JST).date().isoformat(), "rows": rows}
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    for row in rows:
        print(row["venue"], row["status"], row.get("error",""), flush=True)

if __name__ == "__main__":
    main()
