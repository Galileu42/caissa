import sys, tempfile, shutil, sqlite3, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    server.DATA=root;server.DB=root/'puzzles.sqlite';server.TEMP=root/'import.sqlite';server.ARCHIVE=root/'lichess.csv.zst'
    original=server.connect
    server.connect=lambda path=None:original(server.DB if path is None else path)
    server.build(server.ROOT/'demo.csv',server.DB)
    with patch.object(server.threading,'Thread') as worker:
        assert server.start_import(automatic=True)
        assert not server.start_import(automatic=True)
        assert worker.call_count==1
        assert worker.call_args.kwargs['kwargs']=={'reuse':True}
    server.job['phase']='idle'
    with sqlite3.connect(server.DB) as c: c.execute("UPDATE meta SET value='0' WHERE key='demo'")
    c.close()
    with patch.object(server.threading,'Thread') as worker:
        assert not server.start_import(automatic=True)
        assert worker.call_count==0
    before=server.DB.read_bytes()
    assert server.snapshot_changed({'demo':'0','official_etag':'abc'},{'etag':'abc'}) is False
    assert server.snapshot_changed({'demo':'0','official_etag':'abc'},{'etag':'def'}) is True
    with patch.object(server,'remote_snapshot',return_value={'modified':'Wed, 01 Jan 2020 00:00:00 GMT'}),patch.object(server,'download_archive') as download:
        server.import_job();assert server.job['phase']=='done' and server.DB.read_bytes()==before;download.assert_not_called()
    with patch.object(server.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(0,0,0)):
        server.import_job(reuse=True)
        assert server.job['phase']=='error' and server.DB.read_bytes()==before
    class Response(io.BytesIO):
        headers={'Content-Length':'10'}
        def geturl(self):return 'https://database.lichess.org/test'
    with patch.object(server.urllib.request,'urlopen',return_value=Response(b'short')):
        try:server.download_archive();raise AssertionError('truncated download accepted')
        except ValueError:pass
        assert not server.ARCHIVE.exists()
    with patch.object(server.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(0,0,server.MIN_FREE)),patch.object(server,'download_archive'),patch.object(server,'build',return_value=6):
        server.import_job(reuse=True)
        assert server.job['phase']=='error' and server.DB.read_bytes()==before
    sample=root/'sample.csv';shutil.copyfile(server.ROOT/'demo.csv',sample)
    server.import_job(sample)
    assert server.job['phase']=='done' and server.status()['count']==6
print('Importação automática: exclusão mútua, preservação, espaço e download incompleto OK')
