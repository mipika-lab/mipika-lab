"""Build positive-only, date- and venue-scoped FL flags; never infer incident counts."""
import argparse, datetime as dt, json, re
from pathlib import Path
from urllib.parse import urlsplit
JST=dt.timezone(dt.timedelta(hours=9))
def build(reports,target):
    day=dt.date.fromisoformat(target); entries={}
    for venue,report in reports:
        source=report.get("source_url",""); u=urlsplit(source)
        hosts={9:"boatrace-tsu.com",22:"boatrace-fukuoka.com",23:"boatrace-karatsu.jp"}
        if venue not in hosts or u.scheme!="https" or (u.hostname or "").removeprefix("www.")!=hosts[venue]:continue
        try: observed=dt.datetime.fromisoformat(report["observed_at"])
        except (KeyError,ValueError,TypeError):continue
        if observed.tzinfo is None or observed.astimezone(JST).date()!=day:continue
        # PDF reports are tied to a dated card. Karatsu is a meeting snapshot,
        # so use only explicitly scheduled future/current rest periods.
        if venue!=23 and (report.get("status")!="collected" or report.get("date")!=target):continue
        if venue==23 and report.get("basis")!="pre_inspection_snapshot_current_meeting":continue
        for row in report.get("rows",[]):
            reg=row.get("registration",""); days=row.get("days")
            if not re.fullmatch(r"\d{4}",str(reg)) or type(days) is not int or days<=0:continue
            if venue==23:
                try: start=dt.date.fromisoformat(row["start"]);end=dt.date.fromisoformat(row["end"])
                except (KeyError,ValueError,TypeError):continue
                if not day<start<=end or (end-start).days+1!=days:continue
            key=str(reg)
            if key in entries and entries[key].get("venue")!=venue:
                entries[key]=dict(verified=False);continue
            if key in entries and not entries[key].get("verified"):continue
            entries[key]=dict(verified=True,venue=venue,as_of=target,source_url=source)
    return dict(date=target,entries={k:v for k,v in entries.items() if v.get("verified")})
def main():
    p=argparse.ArgumentParser();p.add_argument("date");p.add_argument("--reports",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    reports=[]
    k=a.reports/"karatsu.json"
    if k.exists():reports.append((23,json.loads(k.read_text())))
    f=a.reports/"pdf-report.json"
    if f.exists():reports.extend((r["venue"],r) for r in json.loads(f.read_text()))
    data=build(reports,a.date);a.output.mkdir(parents=True,exist_ok=True)
    (a.output/(a.date.replace("-","")+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print("Verified positive FL flags:",len(data["entries"]))
if __name__=="__main__":main()
