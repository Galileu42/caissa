"""Benchmark a bounded sample of the verified historical ZIP in a disposable library."""
import argparse
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import tempfile
import time
import zipfile
from unittest.mock import patch

import chess.pgn

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from benchmark_real_library import benchmark

SHA256='86732c0a23421da5985f5ba40d9db9bf2be1f6e2456b88629c35740ae71be54d'


def sample_lines(stream,limit):
    count=0
    for line in stream:
        if line.startswith('[Event '):
            if count==limit:break
            count+=1
        yield line


def run(path,limit):
    with path.open('rb') as f:
        digest=hashlib.sha256()
        for block in iter(lambda:f.read(1024**2),b''):digest.update(block)
        if digest.hexdigest()!=SHA256:raise ValueError('O arquivo não corresponde à edição Figshare 4276523 v1.')
    results={'sample_limit':limit,'source_sha256':SHA256,'platform':platform.system(),
             'cpu':platform.processor() or platform.machine(),'python':platform.python_version(),
             'scope':'Primeiros registros por ordem do PGN. Banco temporário. Não extrapole para a base completa.'}
    with (tempfile.TemporaryDirectory(prefix='caissa-figshare-') as directory,
          zipfile.ZipFile(path) as archive,patch.object(server,'DATA',Path(directory)),
          patch.object(server,'GAME_LIBRARY_OVERRIDE',None)):
        def record(seen,added,rejected):
            results['seen']=seen
        def timed(label,fn):
            start=time.perf_counter()
            value=fn()
            results[label+'_seconds']=round(time.perf_counter()-start,4)
            return value
        def ingest():
            with archive.open('all.pgn') as raw,io.TextIOWrapper(raw,encoding='utf-8-sig',errors='replace') as stream:
                return server.broadcast_import_stream(sample_lines(stream,limit),None,None,chess.pgn,
                    folder=server.HIST_FOLDER,before_year=2020,progress=record,
                    attribution=(server.HIST_SOURCE,server.HIST_LICENSE))
        def index():
            with closing(server.game_library_conn()) as c:server.library_search_indexes(c)
            while server.catalogue_batch(chess.pgn,True,50):pass
        results['added'],results['rejected']=timed('import',ingest)
        results['repeat_added'],repeat_rejected=timed('repeat',ingest)
        if not results['added'] or results['repeat_added'] or results['rejected']!=repeat_rejected:
            raise RuntimeError('A importação não foi estável')
        timed('index',index)
        coverage=server.catalogue_status()
        results['coverage']={key:coverage[key] for key in ('total','metadata','indexed','invalid')}
        if results['added']!=coverage['indexed'] or coverage['invalid']:
            raise RuntimeError('A cobertura das posições diverge da importação')
        results['grouped']=timed('grouped',lambda:server.library_query({'catalogue':['1'],'distinct':['1'],'sort':['recent']})['total'])
        results['read_only']=benchmark(server.game_library_path())
        return results


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('zip',type=Path)
    parser.add_argument('--records',type=int,default=1000)
    args=parser.parse_args()
    if not 1<=args.records<=100000:parser.error('--records deve estar entre 1 e 100000')
    print(json.dumps(run(args.zip,args.records),ensure_ascii=False,indent=2))
