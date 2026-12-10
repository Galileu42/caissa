"""Download the original CC BY 4.0 archive and verify every byte before redistribution."""
import hashlib
from pathlib import Path
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

def main():
    output=Path(sys.argv[1]).resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    server.DATA=output.parent
    meta=server.historic_metadata()
    assert meta['size']==870891090 and meta['md5']=='90bed9e33640e7eab354a40dfd1eddb8',meta
    server.historic_download(meta,output)
    with zipfile.ZipFile(output) as archive:
        assert any(x.filename.lower().endswith('.pgn') for x in archive.infolist())
        assert archive.testzip() is None,'ZIP CRC mismatch'
    h=hashlib.sha256()
    with output.open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):h.update(block)
    output.with_suffix('.sha256').write_text(h.hexdigest()+'  '+output.name+'\n',encoding='ascii')
    print('Verified complete historical archive:',output.stat().st_size,'bytes',h.hexdigest(),flush=True)

if __name__=='__main__':main()
