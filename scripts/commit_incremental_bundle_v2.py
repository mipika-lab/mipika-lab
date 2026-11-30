"""Commit a validated bundle in an isolated Git checkout. Never pushes."""
import argparse,subprocess
from pathlib import Path
from validate_incremental_bundle_v2 import validate,FILES

def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()

def commit(root,bundle,allow_production=False):
    if git(root,'status','--porcelain','--untracked-files=no'):
        raise ValueError('Checkout must have no tracked changes')
    base=git(root,'rev-parse','HEAD')
    allowed = ('redesign-v2','incremental-test','main') if allow_production else ('redesign-v2','incremental-test')
    if git(root,'branch','--show-current') not in allowed:
        raise ValueError('Unsupported branch')
    report=validate(root,bundle)
    if not report['added']:return dict(report,commit=None)
    if git(root,'rev-parse','HEAD')!=base:raise ValueError('HEAD changed')
    payload={p:(bundle/p).read_bytes() for p in FILES}
    original={p:(root/p).read_bytes() for p in FILES}
    try:
        for p,blob in payload.items():(root/p).write_bytes(blob)
        git(root,'add','--',*FILES)
        staged=set(git(root,'diff','--cached','--name-only').splitlines())
        if not staged or not staged<=set(FILES) or 'index.html' not in staged:
            raise ValueError('Unexpected staged files')
        git(root,'commit','-m',f"Update verified race history: {report['added']} new races")
    except Exception:
        if git(root,'rev-parse','HEAD')==base:
            git(root,'reset','--',*FILES)
            for p,blob in original.items():(root/p).write_bytes(blob)
        raise
    return dict(report,commit=git(root,'rev-parse','HEAD'))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--bundle',type=Path,default=Path('incremental-bundle'))
    p.add_argument('--allow-production',action='store_true')
    args=p.parse_args()
    print(commit(args.root.resolve(),args.bundle.resolve(),args.allow_production))
