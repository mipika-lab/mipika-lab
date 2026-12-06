"""Publishable rate-only staging. Never infer date or qualification rules from roster alone."""
import argparse,json,re,unicodedata,hashlib
from pathlib import Path
from datetime import datetime,date,timedelta,timezone
from html.parser import HTMLParser
from qualification_final_carry import save_final, restore_reviewed
JST=timezone(timedelta(hours=9))
class Visible(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"): self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ("script","style"): self.hidden=max(0,self.hidden-1)
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)
def norm(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))
def stage(day,folder,output,now,final_store=None,review_dir=None):
    report=json.loads((folder/"report.json").read_text())
    parsed=json.loads((folder/"parsed-candidates.json").read_text())
    audit=json.loads((folder/"program-roster-audit.json").read_text())
    if report["target_date"]!=day or report["capture_date"]!=day or now.astimezone(JST).date().isoformat()!=day:return
    for a in audit:
        v=a["venue"]; key=f"{v:02}"
        try:
            # A partial roster may supply individual rates, but never a cutoff.
            if len(a["meeting_titles"])!=1 or not a["meeting_titles"][0] or len(a["meeting_days"])!=1 or a["program_races"]!=12 or a["candidate_rejections"]!=0 or not a["candidate_racers"]:raise ValueError("roster")
            tables=parsed.get(key,{}).get("candidates",[])
            if len(tables)!=1 or len({r["registration"] for r in tables[0]["rows"]})!=len(tables[0]["rows"]):raise ValueError("ambiguous roster")
            p=next(x for x in report["rows"] if x["venue"]==v)
            stamp=datetime.fromisoformat(p["observed_at"])
            if not 0<=(now-stamp).total_seconds()<=300:raise ValueError("stale")
            raw=(folder/(key+".html")).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=p["sha256"]:raise ValueError("capture hash")
            for enc in ("utf-8","cp932","euc_jp"):
                try: html=raw.decode(enc);break
                except UnicodeError:pass
            else:raise ValueError("encoding")
            visible=Visible();visible.feed(html);page=norm("".join(visible.parts))
            title=a["meeting_titles"][0]
            title_verified=norm(title) in page
            dates=re.findall(r"(?:更新日|更新日時|データ更新|集計日|現在日)[:：]?(\d{4})[年/.-](\d{1,2})[月/.-](\d{1,2})日?",page)
            source_dates={date(*map(int,t)).isoformat() for t in dates}
            source_date=next(iter(source_dates)) if len(source_dates)==1 else None
            meeting_day=int(a["meeting_days"][0])
            start=date.fromisoformat(day)-timedelta(days=meeting_day-1)
            final_snapshot=source_date is not None and start<=date.fromisoformat(source_date)<=date.fromisoformat(day) and "予選最終日終了時点" in page
            if source_dates and source_dates!={day} and not final_snapshot:
                print("RATE_DATE_CONFLICT",v,"expected",day,"found",sorted(source_dates))
                raise ValueError("conflicting source date")
            if final_snapshot and not title_verified and a["identity_check"]!="exact_roster":raise ValueError("historical meeting identity")
            if not title_verified and a["identity_check"]!="exact_roster":raise ValueError("meeting identity")
            verified=title_verified and source_dates=={day}
            table=parsed[key]["candidates"][0]
            rows=[]
            for r in table["rows"]:
                if r["registration"] in a["extra_in_standings"]:continue
                rows.append(dict(registration=r["registration"],points=r["points"],starts=r["starts"],excluded=r.get("excluded_candidate") is True))
            if not rows:raise ValueError("no matching racers")
            feed=dict(schema_version=1,source="official_rates",date=day,venue=v,meeting_verified=verified,meeting_title=title,meeting_start=start.isoformat(),source_title_matched=title_verified,source_date_verified=source_dates=={day},source_data_date=source_date,qualification_final_snapshot=final_snapshot,roster_identity=a["identity_check"],observed_at=p["observed_at"],source_url=p["final_url"],rows=rows)
            dest=output/day.replace("-","")/(key+".json");dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n")
            if final_store is not None and verified and final_snapshot:
                if save_final(final_store,feed):print("RATE_FINAL_SAVED",v)
            print("RATE_READY" if verified else "RATE_PROVISIONAL",v,len(rows))
        except (ValueError,KeyError,StopIteration,TypeError,OSError) as e:
            print("RATE_SKIP",v,str(e))
            if final_store is None or review_dir is None:continue
            try:
                if len(a["meeting_titles"])!=1 or len(a["meeting_days"])!=1 or a["program_races"]!=12:continue
                title=a["meeting_titles"][0]
                start=(date.fromisoformat(day)-timedelta(days=int(a["meeting_days"][0])-1)).isoformat()
                for file in sorted(review_dir.glob("*.json")):
                    rules=json.loads(file.read_text())
                    feed=restore_reviewed(final_store,rules,day=day,venue=v,title=title,meeting_start=start)
                    if feed is None:continue
                    dest=output/day.replace("-","")/(key+".json")
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    tmp=dest.with_suffix(".tmp")
                    tmp.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n")
                    tmp.replace(dest)
                    print("RATE_FINAL_RESTORED",v)
                    break
            except (ValueError,KeyError,TypeError,OSError) as err:print("RATE_RESTORE_SKIP",v,str(err))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("day");p.add_argument("--probes",type=Path,default=Path(".local/qualification-probes"));p.add_argument("--output",type=Path,default=Path(".local/qualification-rates-staged"));p.add_argument("--final-store",type=Path,default=Path(".local/qualification-final"));p.add_argument("--review-dir",type=Path,default=Path("data/qualification-reviewed"));a=p.parse_args()
    stage(a.day,a.probes/a.day.replace("-",""),a.output,datetime.now(JST),a.final_store,a.review_dir)
