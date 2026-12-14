"""Collect dated race-card F/L counts. Pending counts require separate verified evidence."""
import argparse
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup
from urllib.parse import urlparse, parse_qs
from start_penalty_evidence import attach, preserve_verified_pending
from build_fl_ledger_evidence import build as build_ledger_evidence

def parse(html, day, venue, race, registrations):
    soup = BeautifulSoup(html, 'html.parser')
    expected_query = dict(rno=[str(race)], jcd=[f'{venue:02d}'], hd=[day.replace('-', '')])
    for endpoint in ('beforeinfo', 'raceresult'):
        matches = [parse_qs(urlparse(a['href']).query) for a in soup.select('.tab3 a[href]')
                   if urlparse(a['href']).path == '/owpc/pc/race/' + endpoint]
        if len(matches) != 1 or any(matches[0].get(k) != v for k, v in expected_query.items()):
            raise ValueError('Race identity mismatch: ' + endpoint)
    entries = {}
    expected = set(map(str, registrations))
    for tbody in soup.find_all('tbody'):
        for tr in tbody.find_all('tr'):
            cells = [unicodedata.normalize('NFKC', c.get_text(' ', strip=True)) for c in tr.find_all('td', recursive=False)]
            ids = set(m.group(1) for cell in cells for m in re.finditer(r'(?<!\d)(\d{4})\s*/\s*[AB][12](?!\d)', cell))
            if not ids:
                continue
            if len(ids) != 1 or not ids <= expected:
                raise ValueError('Registration mismatch')
            reg = ids.pop()
            counts = [m.groups() for cell in cells if (m := re.fullmatch(r'F\s*(\d+)\s*L\s*(\d+)\s*(?:0?\.\d+|[-ー])', cell))]
            if len(counts) != 1 or reg in entries:
                raise ValueError('Ambiguous F/L counts')
            f, l = map(int, counts[0])
            entries[reg] = {'F': {'current': f, 'pending': None}, 'L': {'current': l, 'pending': None}}
    if set(entries) != expected:
        raise ValueError('Incomplete race')
    return entries

def load_evidence(day, root=Path("data")):
    """Use only complete snapshots explicitly verified for the card date."""
    merged={}
    ledger=root/"fl-ledger.json"
    if ledger.exists():
        merged.update(build_ledger_evidence(json.loads(ledger.read_text(encoding="utf-8")),day)["entries"])
    dated=root/"start-penalty-evidence"/(day.replace("-","")+".json")
    if dated.exists():
        data=json.loads(dated.read_text(encoding="utf-8"))
        if data.get("date")==day and isinstance(data.get("entries"),dict):
            merged.update(data["entries"])
    return merged

def collect(program, output, evidence=None):
    d = json.loads(program.read_text(encoding='utf-8'))
    day, venue, race = d['date'], d['venue'], d['race']
    regs = [str(e['registration']) for e in d['entries']]
    if len(regs) != 6 or len(set(regs)) != 6:
        raise ValueError('Invalid program registrations')
    url = f'https://www.boatrace.jp/owpc/pc/race/racelist?hd={day.replace("-", "")}&jcd={venue:02d}&rno={race}'
    with urlopen(Request(url, headers={'User-Agent': 'MipikaLabResearch/1.0'}), timeout=25) as response:
        if response.geturl() != url:
            raise ValueError('Race card redirect')
        entries = parse(response.read().decode('utf-8'), day, venue, race, regs)
    attach(entries, day, load_evidence(day) if evidence is None else evidence)
    previous = Path('data/start-penalties') / day.replace('-', '') / program.name
    if previous.exists():
        try:
            preserve_verified_pending(entries,json.loads(previous.read_text(encoding='utf-8')),day,venue,race)
        except (OSError,ValueError,TypeError,AttributeError):
            pass
    dest = output / day.replace('-', '') / program.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(dict(date=day, venue=venue, race=race, source_url=url, entries=entries), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('date')
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--programs', type=Path, default=Path('data/programs'))
    p.add_argument('--output', type=Path, default=Path('data/start-penalties'))
    a = p.parse_args()
    dt.date.fromisoformat(a.date)
    paths = sorted((a.programs / a.date.replace('-', '')).glob('??-??.json'))
    if not paths:
        raise SystemExit('No programs')
    if a.limit > 0:
        paths = paths[:a.limit]
    evidence = load_evidence(a.date)
    failures = []
    def run(path):
        try:
            collect(path, a.output, evidence)
            print('OK', path.name, flush=True)
        except Exception as exc:
            failures.append(path.name)
            print('FAIL', path.name, str(exc), flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, paths))
    print('Coverage:', len(paths)-len(failures), '/', len(paths))
    if failures:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
