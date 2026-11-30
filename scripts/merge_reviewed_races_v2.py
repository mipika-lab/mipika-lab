"""Merge explicitly reviewed race records into an isolated analysis preview."""
import datetime as dt
from build_winner_course_analysis_v2 import aggregate

def key(r):
    day=dt.date.fromisoformat(r['date']).isoformat()
    v,n=r['venue'],r['race']
    if type(v) is not int or not 1<=v<=24 or type(n) is not int or not 1<=n<=12:
        raise ValueError('Invalid race key')
    return day,v,n

def merge(base,archive,queue,approvals):
    aggregate(base)
    def index(rows):
        result={}
        for r in rows:
            k=key(r)
            if k in result:raise ValueError('Duplicate race')
            result[k]=r
        return result
    old=index(base['races'])
    candidates=index(archive['races'])
    evidence=index(queue['races'])
    decisions=index(approvals)
    if set(candidates)!=set(evidence):raise ValueError('Evidence coverage mismatch')
    added=[]
    for k,d in decisions.items():
        if k in old:raise ValueError('Existing race cannot be replaced')
        if k not in candidates:raise ValueError('Unknown candidate')
        a,e=candidates[k],evidence[k]
        url=f'https://www.boatrace.jp/owpc/pc/race/raceresult?hd={k[0].replace("-","")}&jcd={k[1]:02d}&rno={k[2]}'
        if d.get('approved') is not True or d.get('reviewer_confirmed') is not True:
            raise ValueError('Explicit review required')
        if d.get('official_url')!=url or e.get('official_url')!=url or not e.get('official_tables'):
            raise ValueError('Official evidence mismatch')
        if a.get('status') not in ('matched','matched_special') or a.get('source_racer')!=5264:
            raise ValueError('Unverified archive candidate')
        if str(d.get('finish'))!=str(a.get('finish')) or d.get('course')!=a.get('course') or str(e.get('archive_finish'))!=str(a.get('finish')) or e.get('archive_course')!=a.get('course'):
            raise ValueError('Finish or course mismatch')
        if a['status']=='matched' and (d.get('winner_course')!=a.get('winner_course') or d.get('winning_method_code')!=a.get('winning_method_code')):
            raise ValueError('Winner metadata mismatch')
        added.append(dict(a,official_url=url,official_reviewed=True))
    result=dict(base,races=sorted([dict(r) for r in old.values()]+added,key=key))
    stats=aggregate(result)
    return result,stats
