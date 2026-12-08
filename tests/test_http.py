import tempfile, sys, threading, urllib.request, urllib.error, json
from pathlib import Path
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
with tempfile.TemporaryDirectory() as d:
    db=Path(d)/'db.sqlite';server.build(server.ROOT/'demo.csv',db)
    original=server.connect;server.connect=lambda path=None:original(db if path is None else path)
    http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
    t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
    url=f'http://127.0.0.1:{http.server_port}'
    try:
        for path in ('/','/app.js','/chess.js','/training.js','/style.css'):
            with urllib.request.urlopen(url+path) as r: assert r.status==200 and r.read()
        with urllib.request.urlopen(url+'/api/status') as r: assert json.load(r)['count']==6
        with urllib.request.urlopen(url+'/api/puzzles?theme=mateIn2') as r: assert len(json.load(r))==2
        for path,headers,data,code in [('/api/status',{'Host':'evil.test'},None,403),('/api/import',{'Origin':'https://evil.test'},b'',403),('/missing',{},None,404)]:
            try: urllib.request.urlopen(urllib.request.Request(url+path,headers=headers,data=data));raise AssertionError('unexpected success')
            except urllib.error.HTTPError as e: assert e.code==code,(e.code,code)
    finally: http.shutdown();http.server_close();t.join()
print('HTTP: arquivos estáticos, API, filtros, host e origem OK')
