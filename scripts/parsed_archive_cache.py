"""Optional parsed archive cache, keyed by source bytes and parser code."""
import gzip
import hashlib
import json
from pathlib import Path
from collect_results import atomic

def fingerprint(path,version,day,quarantine):
    return hashlib.sha256(path.read_bytes()+b"\0"+version.encode()+b"\0"+str(day).encode()+bytes([quarantine])).hexdigest()

def parse_cached(path,day,quarantine,cache,version,parse,unpack):
    key=fingerprint(path,version,day,quarantine)
    target=Path(cache)/f"{day:%Y%m%d}.json.gz"
    try:
        envelope=json.loads(gzip.decompress(target.read_bytes()))
        payload=envelope["payload"]
        raw=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
        if envelope["key"]==key and hashlib.sha256(raw).hexdigest()==envelope["checksum"]:
            rows=payload["rows"]
            records={(v,r):d for v,r,d in rows}
            if len(records)==len(rows):
                return records,payload["rejected"],True
    except (OSError,EOFError,ValueError,KeyError,TypeError,AttributeError):
        pass
    rejected=[]
    records=parse(unpack(path,day),day.isoformat(),rejected if quarantine else None)
    payload={"rows":[[v,r,d] for (v,r),d in records.items()],"rejected":rejected}
    raw=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
    envelope={"key":key,"checksum":hashlib.sha256(raw).hexdigest(),"payload":payload}
    try:
        atomic(target,gzip.compress(json.dumps(envelope,ensure_ascii=False,separators=(",",":")).encode(),compresslevel=3,mtime=0))
    except OSError as exc:
        print("PARSED_CACHE_SAVE_FAILED",str(exc))
    return records,rejected,False
