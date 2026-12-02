import datetime as dt
import json
import time
from pathlib import Path
from collect_daily_programs import acquire
from unpack_lzh import unpack_lzh
from parse_program import parse

dates="251203 251205 251226 260110 260111 260121 260228 260302 260307 260308 260320 260324 260331 260409 260428 260501 260503 260511 260517 260529 260601 260602 260606 260728 260807 260914 260921 261025 261028 261109 261120".split()
root=Path(".local/program-review")
root.mkdir(parents=True,exist_ok=True)
roster=json.loads(Path("data/metadata/racer-sex.json").read_text())
report={}
for token in dates:
    day=dt.datetime.strptime(token,"%y%m%d").date()
    try:
        p=acquire(day,root/"archives",True)
        races=parse(unpack_lzh(p,day.strftime("B%y%m%d.TXT")),day.isoformat())
        venues={}
        for (v,r),record in races.items():
            row=venues.setdefault(str(v),{"races":[],"sexes":[],"unknown_registrations":[],"titles":[]})
            row["races"].append(r)
            if record.get("meeting_title"): row["titles"].append(record["meeting_title"])
            for e in record["entries"]:
                reg=str(e["registration"])
                if reg in roster: row["sexes"].append(roster[reg])
                else: row["unknown_registrations"].append(reg)
        for row in venues.values():
            for k in row: row[k]=sorted(set(row[k]))
        report[str(day)]={"status":"ok","venues":venues}
    except Exception as e:
        report[str(day)]={"status":"failed","error":str(e)}
    time.sleep(1)
(root/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print("PROGRAM_REVIEW",json.dumps(report,ensure_ascii=False))
if any(x["status"]!="ok" for x in report.values()): raise SystemExit(1)
