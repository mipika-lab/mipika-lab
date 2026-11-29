"""Development-only read-only HTTP endpoint for staged V2 JSON."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit

ROUTE=re.compile(r'/data/(?:odds_v2/\d{8}/(?:0[1-9]|1[0-9]|2[0-4])-(?:0[1-9]|1[0-2])\.json|deadlines/\d{8}\.json)')

def handler(root):
    root=Path(root).resolve()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.respond(True)
        def do_HEAD(self):
            self.respond(False)
        def respond(self,body):
            path=urlsplit(self.path).path
            if not ROUTE.fullmatch(path):
                self.send_error(404)
                return
            target=(root/path.removeprefix('/data/')).resolve()
            if root not in target.parents:
                self.send_error(404)
                return
            try:
                data=target.read_bytes()
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            if body:
                self.wfile.write(data)
    return Handler

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    p.add_argument('--port',type=int,default=8765)
    a=p.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',a.port),handler(a.root)) as server:
        server.serve_forever()
