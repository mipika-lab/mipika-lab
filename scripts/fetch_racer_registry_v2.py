"""Fetch official period archives and extract minimal registry using lhafile."""
import io
import json
from pathlib import Path
from urllib.request import Request,urlopen
from build_racer_registry_v2 import parse_registry
import lhafile

BASE='https://www.boatrace.jp/static_extra/pc_static/download/data/kibetsu/'
ARCHIVES=('fan2510.lzh','fan2604.lzh','fan2610.lzh')
MAX=20*1024*1024

def main():
    blobs=[]
    for name in ARCHIVES:
        url=BASE+name
        with urlopen(Request(url,headers={'User-Agent':'MipikaLabAnalysis/1.0'}),timeout=45) as response:
            raw=response.read(MAX+1)
        if not raw or len(raw)>MAX: raise ValueError('Invalid archive size')
        archive=lhafile.Lhafile(io.BytesIO(raw))
        files=[i for i in archive.infolist() if i.filename.lower().endswith('.txt')]
        if not files: raise ValueError('No text records in '+name)
        for info in files:
            if not 0<info.file_size<=MAX: raise ValueError('Invalid member size')
            blobs.append(archive.read(info.filename))
        print('Extracted:',name)
    registry=parse_registry(blobs)
    if registry.get('5264')!='female': raise ValueError('Target registry verification failed')
    Path('racer-registry-v2.json').write_text(json.dumps(registry,sort_keys=True,ensure_ascii=False),encoding='utf-8')
    print('Verified registrations:',len(registry))

if __name__=='__main__':
    main()
