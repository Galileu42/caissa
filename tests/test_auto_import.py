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
    part=server.ARCHIVE.with_suffix('.part')
    def transfer(body,status=200,etag='"v1"',size=10,bounds=None):
        response=Response(body)
        response.status=status
        response.headers={'Content-Length':str(size),'ETag':etag}
        if bounds:response.headers['Content-Range']=bounds
        return response
    def failed(response):
        with patch.object(server.urllib.request,'urlopen',return_value=response):
            try:server.download_archive();raise AssertionError('Incompatible response accepted')
            except ValueError:pass
        assert server.DB.read_bytes()==before
    failed(transfer(b'1234'))
    for bounds,etag in [('bytes 3-9/10','"v1"'),('bytes 4-9/10','"v2"')]:
        failed(transfer(b'567890',206,etag,6,bounds))
        assert part.read_bytes()==b'1234'
    with patch.object(server.urllib.request,'urlopen',return_value=transfer(b'567890',206,'"v1"',6,'bytes 4-9/10')) as request:
        server.download_archive()
        headers=dict(request.call_args.args[0].header_items())
        assert headers['Range']=='bytes=4-' and headers['If-range']=='"v1"'
    assert server.ARCHIVE.read_bytes()==b'1234567890' and not part.exists()
    assert server.cached_puzzles(False,{'etag':'"v1"'}) and not server.cached_puzzles(False,{'etag':'"v2"'})
    server.ARCHIVE.write_bytes(b'abcdefghij')
    assert not server.cached_puzzles(True,{})
    failed(transfer(b'1234'))
    with patch.object(server.urllib.request,'urlopen',return_value=transfer(b'abcdefghij',etag='"v2"')):
        server.download_archive()
        assert server.ARCHIVE.read_bytes()==b'abcdefghij'
    failed(transfer(b'abc'))
    conflict=server.urllib.error.HTTPError(server.URL,416,'Range unavailable',{},None)
    with patch.object(server.urllib.request,'urlopen',side_effect=[conflict,transfer(b'abcdefghij')]) as requests:
        server.download_archive()
        assert not requests.call_args.args[0].has_header('Range')
    server.ARCHIVE.unlink()
    server.ARCHIVE.with_suffix('.part.json').unlink()
    with patch.object(server.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(0,0,server.MIN_FREE)),patch.object(server,'download_archive'),patch.object(server,'build',return_value=6):
        server.import_job(reuse=True)
        assert server.job['phase']=='error' and server.DB.read_bytes()==before
    sample=root/'sample.csv';shutil.copyfile(server.ROOT/'demo.csv',sample)
    server.import_job(sample)
    assert server.job['phase']=='done' and server.status()['count']==6
print('Importação automática: exclusão mútua, preservação, espaço e download incompleto OK')
