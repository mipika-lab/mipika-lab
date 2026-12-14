"""Read-only inventory of tracked data and repeated analysis payloads."""
import collections
import hashlib
import json
import pathlib
import subprocess
import sys

def audit(root):
    files=[pathlib.Path(p.decode()) for p in subprocess.check_output(["git","ls-files","-z"],cwd=root).split(b"\0") if p]
    sizes=collections.Counter()
    hashes=collections.defaultdict(list)
    references=collections.defaultdict(list)
    candidates=("data/csv_odds","data/historical_odds","data/boatcast_odds","preview/","odds.html","odds-status.html","odds-verify.html")
    fields=collections.defaultdict(lambda: collections.Counter())
    counts=collections.Counter()
    for p in files:
        f=root/p
        if not f.is_file() or f.is_symlink(): continue
        group="/".join(p.parts[:2]) if p.parts[0]=="data" else p.parts[0]
        sizes[group]+=f.stat().st_size
        if p.parts[0] in ("data","preview") or p.suffix in (".html",".js",".css"):
            with f.open("rb") as stream:
                digest=hashlib.file_digest(stream,"sha256").hexdigest()
            hashes[(digest,f.stat().st_size)].append(str(p))
        if p.parts[0]!="data" and p.suffix in (".html",".js",".cjs",".mjs",".py",".php",".sh",".yml",".yaml",".json",".md"):
            source=f.read_text(encoding="utf-8",errors="replace")
            for candidate in candidates:
                if candidate in source or candidate.removeprefix("data/") in source:
                    references[candidate].append(str(p))
        if p.parts[:2]!=("data","analysis") or p.suffix!=".json": continue
        doc=json.loads(f.read_text(encoding="utf-8"))
        counts["analysis_files"]+=1
        for entry in doc.get("entries",[]):
            counts["entries"]+=1
            for key,value in entry.items():
                if not isinstance(value,(dict,list)) or not value: continue
                payload=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
                fingerprint=(hashlib.sha256(payload).hexdigest(),len(payload))
                fields[key][fingerprint]+=1
                if key=="motor_history" and isinstance(value,dict):
                    for sub in ("usage_history","unverified_usage_history"):
                        rows=value.get(sub)
                        if not isinstance(rows,list): continue
                        for row in rows:
                            raw=json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
                            # Include venue and motor identity; never merge unrelated motors.
                            identity=json.dumps([doc.get("venue"),entry.get("motor_number"),value.get("cycle_start"),sub]).encode()
                            fields["motor_history."+sub+".row"][(hashlib.sha256(identity+b"\0"+raw).hexdigest(),len(raw))]+=1
    duplicates=[dict(bytes=size,files=paths) for (_,size),paths in hashes.items() if len(paths)>1 and size]
    groups={}
    for key,c in fields.items():
        total=sum(size*n for (_,size),n in c.items())
        distinct=sum(size for _,size in c)
        groups[key]=dict(occurrences=sum(c.values()),unique=len(c),payload_bytes=total,duplicate_payload_bytes=total-distinct)
    return dict(counts=dict(counts),group_bytes=dict(sizes.most_common()),exact_duplicate_groups=len(duplicates),
                exact_duplicate_bytes=sum(x["bytes"]*(len(x["files"])-1) for x in duplicates),
                largest_exact_duplicates=sorted(duplicates,key=lambda x:x["bytes"]*(len(x["files"])-1),reverse=True)[:100],
                analysis_fields=groups,references={k:references[k] for k in candidates},
                caveat="Reference scan is lexical, not proof of non-use. Nested duplicate estimates overlap and exclude reference overhead. No deletions.")
if __name__=="__main__":
    result=audit(pathlib.Path("."))
    pathlib.Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("largest_exact_duplicates","references","group_bytes")},ensure_ascii=False))
