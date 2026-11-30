"""Merge official audited labels without inferring tide station suitability."""
def merge(registry,audit):
    old=registry['venues']
    if sorted(r['venue'] for r in old)!=list(range(1,25)) or sorted(r['venue'] for r in audit)!=list(range(1,25)):
        raise ValueError('Expected exactly 24 unique venues')
    by={r['venue']:r for r in audit}
    out=[]
    for row in old:
        v=row['venue']; a=by[v]
        if a.get('water_quality') not in ('淡水','海水','汽水'):
            raise ValueError('Unverified water quality')
        label=a.get('published_tidal_range')
        if label not in ('あり','なし','有り','無し','有','無'):
            raise ValueError('Unverified tidal range')
        url=f'https://www.boatrace.jp/owpc/pc/data/stadium?jcd={v:02d}'
        if a.get('source_url')!=url:raise ValueError('Source identity mismatch')
        has_range=label in ('あり','有り','有')
        if row.get('tidal_influence') is True and not has_range:
            raise ValueError('Reviewed metadata conflicts with official label')
        out.append(dict(row,water_quality=a['water_quality'],published_tidal_range=has_range,water_metadata_source=url))
    return dict(registry,venues=out)
