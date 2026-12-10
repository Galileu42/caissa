import io,zipfile,json,tempfile,hashlib
from pathlib import Path
import updates,engine
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
with tempfile.TemporaryDirectory() as d:
    root=Path(d);updates.ROOT=root;updates.DATA=root/'data';updates.DATA.mkdir();updates.PENDING=updates.DATA/'pending.zip';updates.CONFIG=updates.DATA/'config.json';(root/'version.json').write_text('{"version":"0.2.0"}');(root/'server.py').write_text('old');(updates.DATA/'puzzles.sqlite').write_bytes(b'preserve')
    def package(ver='0.3.0',extra=None):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            for n in updates.REQUIRED:z.writestr('Caissa/'+n,json.dumps({'version':ver}) if n=='version.json' else 'new')
            if extra:z.writestr(extra,'bad')
        return buf.getvalue()
    for raw in [package('0.1.0'),package(extra='../oops'),package(extra='Caissa/data/puzzles.sqlite')]:
        try:updates.inspect(raw);raise AssertionError('unsafe package accepted')
        except ValueError:pass
    raw=package();updates.save_config('https://example.test/manifest.json');manifest={'version':'0.3.0','url':'https://example.test/caissa.zip','sha256':'0'*64}
    updates.get=lambda url,limit:json.dumps(manifest).encode() if url.endswith('.json') else raw
    try:updates.download();raise AssertionError('invalid hash accepted')
    except ValueError:pass
    manifest['sha256']=hashlib.sha256(raw).hexdigest();assert updates.download()['version']=='0.3.0'
    with patch.object(updates,'get',side_effect=AssertionError('download duplicado')):
        assert updates.manifest()['available'] is False
        assert updates.manifest()['pending'] is True
        with ThreadPoolExecutor(max_workers=4) as pool:
            assert all(x['already_downloaded'] for x in pool.map(lambda _:updates.download(),range(8)))
        assert updates.stage(package('0.4.0'))['version']=='0.3.0'
    assert updates.apply_pending()=='0.3.0';assert (root/'server.py').read_text()=='new';assert (updates.DATA/'previous-version/server.py').read_text()=='old';assert (updates.DATA/'puzzles.sqlite').read_bytes()==b'preserve';assert not updates.PENDING.exists()
try:engine.analyze('bad\nquit');raise AssertionError('bad FEN accepted')
except ValueError:pass
print('Atualizador: versão, caminhos, hash, instalação e preservação de dados OK')

from launcher import should_restart
assert should_restart({'pending':True,'restart_requested':True},False,False)
assert not should_restart({'pending':True,'restart_requested':True},False,True)
assert not should_restart({'pending':True,'restart_requested':True},True,False)
assert not should_restart({'pending':True,'restart_requested':False},False,False)
assert not should_restart({'pending':False,'restart_requested':True},False,False)


with tempfile.TemporaryDirectory() as d:
    root=Path(d);data=root/'data';data.mkdir()
    with patch.object(updates,'ROOT',root),patch.object(updates,'DATA',data),patch.object(updates,'PENDING',data/'pending.zip'):
        for n in updates.REQUIRED:(root/n).write_text(json.dumps({'version':'1.0.0'}) if n=='version.json' else 'old')
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            for n in updates.REQUIRED:z.writestr(n,json.dumps({'version':'1.1.0'}) if n=='version.json' else 'new')
        (data/'profile.sqlite').write_bytes(b'keep')
        updates.stage(buf.getvalue());assert updates.apply_pending()=='1.1.0'
        assert updates.previous_version()=='1.0.0'
        assert updates.rollback_previous()=='1.0.0'
        assert (root/'app.js').read_text()=='old'
        assert (data/'rollback-from-1.1.0'/'app.js').read_text()=='new'
        assert (data/'profile.sqlite').read_bytes()==b'keep'
print('Offline rollback: previous version and library preservation OK')
with tempfile.TemporaryDirectory() as d:
    import sqlite3
    from contextlib import closing
    data=Path(d)
    with patch.object(updates,'DATA',data),patch.dict('os.environ',{'LOCALAPPDATA':str(data/'unused')}):
        with closing(sqlite3.connect(data/'games.sqlite')) as c:
            with c:
                c.execute('CREATE TABLE game_shared_pgn(game_id INTEGER PRIMARY KEY)')
                c.execute('INSERT INTO game_shared_pgn VALUES(1)')
        try:updates.ensure_library_rollback_compatible('1.50.1');raise AssertionError('incompatible rollback accepted')
        except ValueError:pass
        updates.ensure_library_rollback_compatible('1.50.4')
print('Shared PGN rollback protection OK')
