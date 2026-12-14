# Legacy odds retirement

Retired: collect-odds.yml, collect-csv-odds.yml, collect_odds.py, collect_csv_odds.py. Both collectors had a fixed 2026-01-01 to 2026-10-30 range and manual-only workflows. Repository code search found no callers other than their own workflows. Existing historical_odds and csv_odds data are retained, as are Boatcast collectors and all odds pages, because old odds views still reference these datasets. Active odds v2, synthetic odds and analysis collectors are not changed. Deleted source is recoverable from Git history.

Before removing any data or preview pages, inspect tracked references and browser routes, and preserve a recoverable archive. Do not infer non-use from a lexical search alone.
