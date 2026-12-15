"""Exercise actual gzip package on localhost without mocking analysis requests."""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

def main(root,source):
    latest={}
    for p in sorted(source.glob("[0-9]"*8+"/??-??.json")):
        latest[int(p.name[:2])]=p
    cases={venue:(p,json.loads(p.read_bytes())) for venue,p in latest.items()}
    if not cases:raise ValueError("no cases")
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}"
    verified=0
    try:
        with sync_playwright() as pw:
            for engine in (pw.chromium,pw.webkit):
                browser=engine.launch()
                page=browser.new_page(viewport={"width":393,"height":852})
                # Load a minimal page from the actual package and its actual loader.
                page.goto(base+"/analysis-loader.js")
                page.add_script_tag(url=base+"/analysis-loader.js?v=3-gzip")
                assert page.evaluate("MipikaAnalysis.enabled()") is True
                for p,d in cases.values():
                    ctx={k:d[k] for k in ("date","venue","race")}
                    got=page.evaluate("ctx=>MipikaAnalysis.read(ctx,{enabled:true})",ctx)
                    if got!=d:raise ValueError("browser round trip "+str(p))
                    verified+=1
                # Exercise the real race and motor page scripts in both engines.
                for p,d in reversed(list(cases.values())):
                    program=root/"data"/"programs"/p.parent.name/p.name
                    if not program.is_file():continue
                    b=json.loads(program.read_bytes())
                    ids=lambda x:sorted((e["lane"],str(e["registration"]),e.get("motor_number")) for e in x["entries"])
                    if ids(b)!=ids(d):continue
                    query=f"?date={d['date']}&venue={d['venue']}&race={d['race']}"
                    for prefix in ("","preview/"):
                        page.goto(base+"/"+prefix+"race-detail.html"+query,wait_until="domcontentloaded")
                        try:
                            page.wait_for_function("document.querySelector('#status')?.textContent.includes('独自集計')",timeout=45000)
                        except Exception:
                            print("RACE_PAGE_FAILURE",page.url,page.locator("#status").inner_text(),flush=True)
                            raise
                        page.goto(base+"/"+prefix+"motor-detail.html"+query+"&lane=1",wait_until="domcontentloaded")
                        page.wait_for_function("document.querySelector('#title')?.textContent.includes('号機')",timeout=45000)
                    break
                else:raise ValueError("no matching program and analysis")
                browser.close()
    finally:server.shutdown()
    print("GZIP_BROWSER",json.dumps({"verified":verified,"venues":len(cases),"engines":2,"actual_pages":8}))
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
