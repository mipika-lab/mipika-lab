"""Reconcile only explicitly verified incident and rest records; never infer from absence."""
from datetime import date

def pending_counts(registration, target, evidence):
    day = date.fromisoformat(target)
    row = evidence.get(str(registration))
    if not row or row.get('complete') is not True:
        return {'F': None, 'L': None}
    if row.get('as_of') != target:
        return {'F': None, 'L': None}
    result = {'F': 0, 'L': 0}
    seen = set()
    for incident in row.get('incidents', []):
        kind = incident.get('kind')
        identity = incident.get('id')
        if kind not in result or not identity or identity in seen or not incident.get('source_url'):
            return {'F': None, 'L': None}
        seen.add(identity)
        if incident.get('status') == 'pending':
            result[kind] += 1
        elif incident.get('status') != 'served':
            return {'F': None, 'L': None}
    return result

def attach(entries, target, evidence):
    for registration, counts in entries.items():
        pending = pending_counts(registration, target, evidence)
        for kind in ('F', 'L'):
            counts[kind]['pending'] = pending[kind]
    return entries

if __name__ == '__main__':
    day = '2026-12-03'
    def incident(i, status, kind='F'):
        return {'id': i, 'kind': kind, 'status': status, 'source_url': 'https://example.org/test'}
    e = {'1234': {'complete': True, 'as_of': day, 'incidents': [incident('previous-term', 'served'), incident('current-term', 'pending')]}}
    assert pending_counts('1234', day, e) == {'F': 1, 'L': 0}
    assert pending_counts('1234', '2026-12-04', e) == {'F': None, 'L': None}
    assert pending_counts('9999', day, e) == {'F': None, 'L': None}
    e['1234']['incidents'].append(incident('prior-term-L', 'pending', 'L'))
    assert pending_counts('1234', day, e) == {'F': 1, 'L': 1}
    print('Synthetic reconciliation checks passed')
