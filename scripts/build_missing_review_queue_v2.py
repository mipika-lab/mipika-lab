"""Join archive candidates and official evidence by race key, never approve automatically."""
import json
from pathlib import Path
def key(r):
    return r['date'],r['venue'],r['race']
def build(archive,evidence):
    src={key(r):r for r in archive['races']}
    official={key(r):r for r in evidence}
    if len(src)!=len(archive['races']) or len(official)!=len(evidence):
        raise ValueError('Duplicate race keys')
    if set(src)!=set(official):
        raise ValueError('Evidence coverage mismatch')
    rows=[]
    for k,a in sorted(src.items()):
        e=official[k]
        if 'error' in e or not e.get('candidate_tables'):
            raise ValueError('Official evidence missing')
        if (a.get('finish'),a.get('course'))!=(e.get('archive_finish'),e.get('archive_course')):
            raise ValueError('Archive evidence linkage mismatch')
        rows.append(dict(date=k[0],venue=k[1],race=k[2],archive_finish=a.get('finish'),archive_course=a.get('course'),archive_status=a.get('status'),official_url=e['source_url'],official_tables=e['candidate_tables'],status='needs_finish_course_review',approved=False))
    return dict(schema_version=1,count=len(rows),races=rows)
def main():
    archive=json.loads(Path('missing-races-preview.json').read_text(encoding='utf-8'))
    evidence=json.loads(Path('missing-official-result-review.json').read_text(encoding='utf-8'))
    out=build(archive,evidence)
    Path('missing-review-queue.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Candidates awaiting review:',out['count'])
    for r in out['races']:
        print(r['date'],r['venue'],r['race'],r['archive_finish'],r['archive_course'],r['official_url'])
if __name__=='__main__':main()
