"""Content-addressed racer summary reuse; never authoritative over source rows."""
import hashlib
import json
import os
from pathlib import Path

FIELDS=("finish","st","start_status","_st_rank","_winner_method","_winner_course","course","_other_finishes","_date","_venue","_race","finish_status")

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()

class SummaryCache:
    def __init__(self,path,version):
        self.path=Path(path)
        self.version=version
        self.old={}
        self.new={}
        self.hits=0
        self.misses=0
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data["version"]==version and isinstance(data["entries"],dict) and digest(data["entries"])==data["checksum"]:
                self.old=data["entries"]
        except (OSError,ValueError,KeyError,TypeError):
            pass

    def get(self,rows,include_other,compute):
        # Preserve order, and distinguish missing fields from explicit null.
        key=digest([include_other,[{k:r[k] for k in FIELDS if k in r} for r in rows]])
        if key in self.new:
            self.hits+=1
            return self.new[key]
        if key in self.old:
            value=self.old[key]
            self.hits+=1
        else:
            value=compute(rows,include_other)
            self.misses+=1
        self.new[key]=value
        return value

    def save(self):
        payload={"version":self.version,"entries":self.new,"checksum":digest(self.new)}
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_name(self.path.name+".tmp-"+str(os.getpid()))
        try:
            tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)
        print("RACER_SUMMARY_CACHE",json.dumps({"hits":self.hits,"misses":self.misses}))
