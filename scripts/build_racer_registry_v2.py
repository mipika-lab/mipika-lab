"""Extract only registration number and sex code from official fixed-width racer files.
Layout: https://www.boatrace.jp/owpc/pc/extra/data/layout.html
Input: extracted (not compressed) official period files.
"""
import argparse
import json
from pathlib import Path

def parse_registry(blobs):
    registry={}
    conflicts=set()
    for blob in blobs:
        for line in blob.splitlines():
            if not line.strip():
                continue
            if len(line)<49 or not line[:4].isdigit():
                raise ValueError('Invalid fixed-width record')
            number=line[:4].decode('ascii')
            code=line[48:49]
            if code not in (b'1',b'2'):
                raise ValueError('Invalid sex code for '+number)
            category={b'1':'male',b'2':'female'}[code]
            if number in registry and registry[number]!=category:
                conflicts.add(number)
            registry[number]=category
    for number in conflicts:
        registry.pop(number,None)
    if not registry:
        raise ValueError('Empty registry')
    return registry

def main():
    p=argparse.ArgumentParser()
    p.add_argument('files',nargs='+',type=Path)
    p.add_argument('--output',type=Path,default=Path('racer-registry-v2.json'))
    args=p.parse_args()
    registry=parse_registry([f.read_bytes() for f in args.files])
    args.output.write_text(json.dumps(registry,ensure_ascii=False,sort_keys=True,indent=2),encoding='utf-8')
    print('Verified registrations:',len(registry))

if __name__=='__main__':
    main()
