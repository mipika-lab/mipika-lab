"""Discover, verify and prepare a history preview without changing published files."""
import argparse,json,time
from pathlib import Path
from append_verified_history_v2 import append_verified
from verify_incremental_result_v2 import fetch_verified
from extract_analysis_targets_v2 import extract

def prepare(html,discovery,verify=fetch_verified):
    verified=[];errors=[]
    for candidate in discovery['ready']:
        try:verified.append(verify(candidate))
        except Exception as e:errors.append(dict(date=candidate['date'],venue=candidate['venue'],race=candidate['race'],error=str(e)))
    if errors:
        return html,dict(status='blocked',added=[],errors=errors,verified=verified,pending=discovery['pending'])
    updated,added=append_verified(html,verified)
    return updated,dict(status='preview',added=added,errors=[],verified=verified,pending=discovery['pending'],history_count=len(extract(updated)['races']))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=Path('incremental-results-review.json'))
    p.add_argument('--output',type=Path,default=Path('incremental-preview'))
    args=p.parse_args()
    if args.output.exists():raise ValueError('Output must be new')
    html=Path('index.html').read_text(encoding='utf-8')
    discovery=json.loads(args.input.read_text(encoding='utf-8'))
    def retry(candidate):
        for attempt in range(3):
            try:return fetch_verified(candidate)
            except Exception:
                if attempt==2:raise
                time.sleep(2**attempt)
    updated,report=prepare(html,discovery,retry)
    args.output.mkdir()
    (args.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if report['status']=='blocked':raise SystemExit('Official verification failed; no history preview generated')
    (args.output/'index.html').write_text(updated,encoding='utf-8')
    print('Preview only:',len(report['added']),'new races;',report['history_count'],'total')
if __name__=='__main__':main()
