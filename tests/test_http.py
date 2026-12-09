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
        with urllib.request.urlopen(url+'/api/status') as r:
            status=json.load(r); assert status['count']==6
        installed=server.updates.version()
        assert status['version']==installed
        assert status['auto_restart'] is False and status['restart_requested'] is False
        req=urllib.request.Request(url+'/api/update/restart',data=b'{}',headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req) as r: assert json.load(r)['accepted'] is False
        from unittest.mock import patch
        with patch.object(server,'AUTO_RESTART',True),patch.object(server.updates,'pending_info',return_value={'version':'99.0.0'}):
            with urllib.request.urlopen(req) as r: assert json.load(r)['accepted'] is True
            with urllib.request.urlopen(url+'/api/status') as r: assert json.load(r)['restart_requested'] is True
        server.RESTART_REQUESTED.clear()
        archive={'archives':['https://api.chess.com/pub/player/testuser/games/2026/12','https://example.test/games/2026/11']}
        game={'rules':'chess','end_time':1234567890,'pgn':'1. e4 e5 *','white':{'username':'testuser','rating':1000,'result':'win'},'black':{'username':'other','rating':1100,'result':'resigned'},'time_class':'rapid','rated':True}
        with patch.object(server,'chess_fetch',side_effect=[archive,{'games':[game,{**game,'rules':'chess960'}]}]):
            with urllib.request.urlopen(url+'/api/chesscom/archives?username=testuser') as r: assert json.load(r)['months']==['2026/12']
            with urllib.request.urlopen(url+'/api/chesscom/games?username=testuser&month=2026%2F12') as r: assert len(json.load(r)['games'])==1
        try: server.chess_username('../bad');raise AssertionError('unsafe username')
        except ValueError: pass
        def assert_version(expected):
            with urllib.request.urlopen(url+'/') as r: html=r.read().decode('utf-8')
            assert f'CAISSA / {expected}</small>' in html
            assert f'<p id="version">Versão {expected}</p>' in html
            assert '__CAISSA_VERSION__' not in html
            with urllib.request.urlopen(url+'/api/status') as r: assert json.load(r)['version']==expected
        assert_version(installed)
        # Simulate a future installed version without changing the HTML template.
        from unittest.mock import patch
        with patch.object(server.updates,'version',return_value='99.42.7'):
            assert_version('99.42.7')
        with urllib.request.urlopen(url+'/api/puzzles?theme=mateIn2') as r: assert len(json.load(r))==2
        for path,headers,data,code in [('/api/status',{'Host':'evil.test'},None,403),('/api/import',{'Origin':'https://evil.test'},b'',403),('/api/profile',{'Sec-Fetch-Site':'cross-site'},None,403),('/api/profile',{'Origin':'https://evil.test'},None,403),('/api/analyze',{'Content-Type':'text/plain'},b'{}',415),('/api/update/local',{'Content-Type':'text/plain'},b'bad',415),('/missing',{},None,404)]:
            try: urllib.request.urlopen(urllib.request.Request(url+path,headers=headers,data=data));raise AssertionError('unexpected success')
            except urllib.error.HTTPError as e: assert e.code==code,(e.code,code)
        # Send the malformed headers together, without racing the server's early close.
        import socket
        with socket.create_connection(('127.0.0.1',http.server_port),timeout=5) as sock:
            sock.sendall(('POST /api/analyze HTTP/1.1\r\nHost: 127.0.0.1:'+str(http.server_port)+'\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n').encode())
            assert b' 400 ' in sock.recv(4096).split(b'\r\n',1)[0]
    finally: http.shutdown();http.server_close();t.join()
print('HTTP: arquivos estáticos, API, filtros, host e origem OK')
