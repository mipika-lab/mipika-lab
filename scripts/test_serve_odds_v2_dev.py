import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from serve_odds_v2_dev import handler
from stage_odds_v2 import publish

class HTTPTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'public'
        self.src=Path(tmp.name)/'source'
        self.rel='odds_v2/20261129/13-08.json'
        self.path='/data/'+self.rel
        self.day='2026-11-29'
        self.snapshot=dict(schema_version=1,date=self.day,venue=13,race=8,checked_at=self.day+'T12:00:00+09:00',is_fixed=False,odds={k:{} for k in ('trifecta','trio','exacta','quinella','quinella_place','win','place')})
        self.stage()
        self.server=ThreadingHTTPServer(('127.0.0.1',0),handler(self.root))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.base='http://127.0.0.1:'+str(self.server.server_port)
    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
    def stage(self):
        p=self.src/self.rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(self.snapshot))
        publish(self.src,self.root,self.day)
    def read(self,path,method='GET'):
        with urlopen(Request(self.base+path,method=method),timeout=5) as res:
            return res.status,res.headers,res.read()
    def test_snapshot(self):
        status,headers,body=self.read(self.path)
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body),self.snapshot)
        self.assertEqual(headers['Content-Type'],'application/json; charset=utf-8')
    def test_no_cache(self):
        self.assertEqual(self.read(self.path)[1]['Cache-Control'],'no-store')
    def test_head(self):
        status,headers,body=self.read(self.path,'HEAD')
        self.assertEqual(status,200)
        self.assertEqual(body,b'')
        self.assertGreater(int(headers['Content-Length']),0)
    def test_deadline(self):
        p=self.src/'deadlines/20261129.json'
        p.parent.mkdir(parents=True,exist_ok=True)
        d=dict(date=self.day,collected_at=self.snapshot['checked_at'],venues={})
        p.write_text(json.dumps(d))
        self.stage()
        self.assertEqual(json.loads(self.read('/data/deadlines/20261129.json')[2]),d)
    def test_updated_snapshot(self):
        self.snapshot['checked_at']=self.day+'T12:00:30+09:00'
        self.stage()
        self.assertEqual(json.loads(self.read(self.path)[2]),self.snapshot)
    def test_missing_and_internal_routes(self):
        p=self.root/'odds_v2/20261129/collection-coverage.json'
        p.write_text('{}')
        for path in ('/data/odds_v2/20261129/13-09.json','/data/odds_v2/20261129/collection-coverage.json','/data/odds_v2/20261129/','/data/../secret','/data/%2e%2e/secret'):
            with self.subTest(path=path),self.assertRaises(HTTPError) as cm:
                self.read(path)
            self.assertEqual(cm.exception.code,404)
    def test_write_rejected(self):
        with self.assertRaises(HTTPError) as cm:
            self.read(self.path,'POST')
        self.assertEqual(cm.exception.code,501)
        self.assertEqual(json.loads(self.read(self.path)[2]),self.snapshot)
    def test_symlink_escape(self):
        outside=self.src/self.rel
        link=self.root/'odds_v2/20261129/13-09.json'
        link.symlink_to(outside)
        with self.assertRaises(HTTPError) as cm:
            self.read('/data/odds_v2/20261129/13-09.json')
        self.assertEqual(cm.exception.code,404)

if __name__=='__main__':
    unittest.main()
