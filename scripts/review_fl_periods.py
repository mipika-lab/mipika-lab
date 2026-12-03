"""Review typed incidents against independently sourced rest dates and assignments.
No publication and no inference of zero from missing records.
"""
import argparse
import json
from datetime import date
from pathlib import Path
from plan_start_penalty_review import plan

def review(candidates, incidents, periods, assignments):
    target=date.fromisoformat(candidates['date'])
    output=[]
    for row in candidates['entries']:
        reg=row['registration']
        verified=[]
        for incident in incidents.get(reg, []):
            if incident.get('kind') not in ('F','L') or not incident.get('source_url'):
                continue
            matches=[p for p in periods.get(reg, []) if p.get('incident_id')==incident.get('id') and p.get('source_url') and p.get('official') is True]
            if len(matches)!=1:continue
            p=matches[0]
            start,end=map(date.fromisoformat,(p['start'],p['end']))
            happened=date.fromisoformat(incident['date'])
            if not happened<=target or not happened<start<=end:continue
            slots=assignments.get(reg)
            if slots is None:continue
            conflict=any(date.fromisoformat(s['start'])<=end and date.fromisoformat(s['end'])>=start for s in slots)
            if conflict:continue
            verified.append(dict(id=incident['id'],kind=incident['kind'],
                status='served' if target>end else 'pending',
                source_url=p['source_url'],incident_source_url=incident['source_url'],
                start=p['start'],end=p['end']))
        output.append(dict(registration=reg,verified_incidents=verified,
            complete=False,as_of=candidates['date']))
    return output

def self_test():
    c={'date':'2026-12-03','entries':[{'registration':'1234'}]}
    i={'1234':[{'id':'old','kind':'F','date':'2026-10-20','source_url':'fixture'}]}
    p={'1234':[{'incident_id':'old','start':'2026-12-04','end':'2027-01-02','official':True,'source_url':'fixture'}]}
    assert review(c,i,p,{'1234':[]})[0]['verified_incidents'][0]['status']=='pending'
    assert not review(c,i,p,{'1234':[{'start':'2026-12-15','end':'2026-12-20'}]})[0]['verified_incidents']
    assert not review(c,i,p,{})[0]['verified_incidents']
    c['date']='2027-01-03'
    assert review(c,i,p,{'1234':[]})[0]['verified_incidents'][0]['status']=='served'
    assert not review(c,i,p,{'1234':[]})[0]['complete']
    print('F/L reconciliation fixture checks passed')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--date')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--root',type=Path,default=Path('data/start-penalties'))
    args=parser.parse_args()
    if args.self_test:self_test()
    else:
        if not args.date or not args.input:parser.error('date and input required')
        data=json.loads(args.input.read_text())
        print(json.dumps(review(plan(args.root,args.date),data['incidents'],data['periods'],data['assignments']),ensure_ascii=False))
