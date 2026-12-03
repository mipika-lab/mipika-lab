"""Apply dated, explicitly reviewed incident evidence to existing race cards offline."""
import argparse
import json
from pathlib import Path
from datetime import date
from start_penalty_evidence import pending_counts

def apply(root, target, evidence, output):
    if evidence.get('date') != target: raise ValueError('Evidence date mismatch')
    key=target.replace('-','')
    paths=sorted((root/key).glob('??-??.json'))
    if not paths: raise ValueError('No saved cards')
    reviewed=set()
    unknown=set()
    for p in paths:
        data=json.loads(p.read_text())
        if data.get('date')!=target: raise ValueError('Card date mismatch')
        for reg, counts in data['entries'].items():
            pending=pending_counts(reg,target,evidence['entries'])
            for kind in ('F','L'):
                if pending[kind] is not None:
                    counts[kind]['pending']=pending[kind]
            (reviewed if all(counts[k]['pending'] is not None for k in ('F','L')) else unknown).add(reg)
        dest=output/key/p.name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Cards:',len(paths),'fully reviewed:',len(reviewed),'unknown:',len(unknown))
    return len(paths)

def self_test():
    target='2026-12-03'
    # User-confirmed case, test fixture only; never published as official evidence.
    row={'complete':True,'as_of':target,'incidents':[
        {'id':'first','kind':'F','status':'served','source_url':'fixture'},
        {'id':'second','kind':'F','status':'pending','source_url':'fixture'}]}
    assert pending_counts('5264',target,{'5264':row})=={'F':1,'L':0}
    assert pending_counts('5264','2027-01-17',{'5264':row})=={'F':None,'L':None}
    assert pending_counts('9999',target,{'5264':row})=={'F':None,'L':None}
    print('Carryover fixture passed')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--date')
    p.add_argument('--evidence',type=Path)
    p.add_argument('--root',type=Path,default=Path('data/start-penalties'))
    p.add_argument('--output',type=Path,default=Path('.local/start-penalties'))
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        if not a.date or not a.evidence:p.error('date and evidence required')
        date.fromisoformat(a.date)
        apply(a.root,a.date,json.loads(a.evidence.read_text()),a.output)
