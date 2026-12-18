"""Scale test in a new disposable SQLite library. Optional dependency: psutil."""
import argparse
from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import statistics
import sys
import tempfile
import threading
import time
import zipfile

import psutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

def peak():
    if os.name=='nt':return psutil.Process().memory_info().peak_wset
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)

def note(phase,**data):
    print(json.dumps(dict(phase=phase,**data),ensure_ascii=False),flush=True)

def measure(phase,fn):
    t=time.perf_counter()
    cpu=time.process_time()
    value=fn()
    elapsed=time.perf_counter()-t
    spent=time.process_time()-cpu
    note(phase,wall_s=round(elapsed,6),cpu_s=round(spent,6),cpu_pct=round(100*spent/elapsed,2),
         peak_rss=peak(),sqlite_bytes=sum(p.stat().st_size for p in server.DATA.glob('games.sqlite*')))
    return value

def synthetic(rows):
    # This set-based load only measures SQL throughput. There are no moves.
    with closing(server.game_library_conn()) as db:
        for start in range(0,rows,50000):
            with db:
                db.execute("""WITH RECURSIVE n(i) AS
                  (SELECT ? UNION ALL SELECT i+1 FROM n WHERE i+1<?)
                  INSERT INTO games(digest,folder,white,black,event,date,result,pgn)
                  SELECT printf('%064x',i),'Histórico · PGN','Player '||(i%20000),
                  'Opponent '||(i%17001),'Tournament '||(i%1501),
                  printf('%04d.%02d.%02d',1900+i%127,1+i%12,1+i%28),'1-0','' FROM n""",
                  (start,min(rows,start+50000)))
            if start%1000000==950000:note('progress',loaded=start+50000)
    return rows

def real(path,rows,pause_at):
    import chess.pgn
    from benchmark_figshare import sample_lines,SHA256
    stop=threading.Event()
    added=seen=0
    def progress(n,inserted,rejected):
        nonlocal seen
        if n%10000==0 and n!=seen:note('progress',seen=n,added=added+inserted,rejected=rejected)
        seen=n
        if pause_at and n==pause_at and not added:stop.set()
    def ingest():
        options={'resume_key':f'sample:{SHA256}:{rows}'} if pause_at else {}
        with zipfile.ZipFile(path) as archive,archive.open('all.pgn') as raw,io.TextIOWrapper(raw,encoding='utf-8-sig',errors='replace') as stream:
            return server.broadcast_import_stream(sample_lines(stream,rows),None,None,chess.pgn,
                folder=server.HIST_FOLDER,before_year=2020,progress=progress,stop=stop,
                attribution=(server.HIST_SOURCE,server.HIST_LICENSE),**options)
    if pause_at:
        try:ingest()
        except InterruptedError:
            assert seen==pause_at and stop.is_set()
            stop.clear()
            with closing(server.game_library_conn()) as db:
                added=db.execute('SELECT count(*) FROM games').fetchone()[0]
            note('pause',seen=seen,added=added)
        else:raise AssertionError('Pause not reached')
    new,rejected=ingest()
    added+=new
    note('real_import',seen=seen,accepted=added,rejected=rejected,duplicate=seen-rejected-added)
    return added

def indexes():
    with closing(server.game_library_conn()) as db:server.library_search_indexes(db)
    while server.discovery_batch(50000):pass

def probes(count):
    with closing(server.game_library_conn()) as db:
        who,event,date=db.execute("SELECT white,event,date FROM games WHERE id=43").fetchone()
        assert db.execute('SELECT COUNT(*) FROM games').fetchone()[0]==count
        expected=db.execute('SELECT COUNT(*) FROM games WHERE white=? OR black=?',(who,who)).fetchone()[0]
    def probe(label,params,total=None):
        times=[]
        for _ in range(3):
            begin=time.perf_counter()
            result=server.library_query({'catalogue':['1'],'sort':['recent'],**params})
            times.append(round(1000*(time.perf_counter()-begin),3))
            if total is not None:assert result['total']==total,(label,total,result['total'])
            assert 0<len(result['rows'])<=30
        note(label,ms=times,median_ms=statistics.median(times),matched=result['total'])
    probe('exact_player',{'player_exact':[who]},expected)
    probe('event_year',{'event':[event],'year':[date[:4]]})
    probe('recent',{},count)
    probe('grouped',{'distinct':['1']},count)
    probe('deep_page',{'offset':[str(min(100000,count-30))]},count)

def run(args,directory):
    server.DATA=directory
    server.GAME_LIBRARY_OVERRIDE=None
    kind='real' if args.figshare else 'synthetic'
    note('environment',kind=kind,rows=args.rows,version=server.updates.version(),system=platform.platform(),
         logical_cpus=os.cpu_count(),cpu=platform.processor() or platform.machine(),ram=psutil.virtual_memory().total,
         python=platform.python_version(),sqlite=sqlite3.sqlite_version,free=shutil.disk_usage(directory).free)
    if args.figshare:
        from benchmark_figshare import SHA256
        with args.figshare.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=SHA256:raise ValueError('Unexpected Figshare digest')
    t=time.perf_counter()
    cpu=time.process_time()
    n=measure('load',lambda:real(args.figshare,args.rows,args.pause_at) if args.figshare else synthetic(args.rows))
    measure('indexes',indexes)
    wall=time.perf_counter()-t
    spent=time.process_time()-cpu
    note('ready',rows=n,wall_s=round(wall,4),cpu_s=round(spent,4),cpu_pct=round(100*spent/wall,2),
         peak_rss=peak(),sqlite_bytes=server.game_library_path().stat().st_size)
    measure('search',lambda:probes(n))
    with closing(server.game_library_conn()) as db:
        assert measure('quick_check',lambda:db.execute('PRAGMA quick_check').fetchone()[0])=='ok'
        if args.figshare:
            h=hashlib.sha256()
            for row in db.execute('SELECT * FROM games ORDER BY id'):
                h.update(json.dumps(tuple(row),ensure_ascii=False).encode('utf-8'))
            note('content',sha256=h.hexdigest())
    note('complete',rows=n,peak_rss=peak(),sqlite_bytes=server.game_library_path().stat().st_size)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--rows',type=int,required=True)
    parser.add_argument('--directory',type=Path,default=Path.cwd())
    parser.add_argument('--figshare',type=Path)
    parser.add_argument('--keep-new',action='store_true',help='Keep the new test directory for further measurements')
    parser.add_argument('--pause-at',type=int,default=0,help='Pause a real sample and reopen the stream after a multiple of 1000 records')
    args=parser.parse_args()
    if not 100<=args.rows<=(100000 if args.figshare else 13000000):parser.error('Invalid size')
    if args.pause_at and (not args.figshare or not 0<args.pause_at<args.rows or args.pause_at%1000):parser.error('Invalid pause')
    if shutil.disk_usage(args.directory).free<args.rows*(2200 if args.figshare else 700)+512*1024**2:
        parser.error('Insufficient space')
    if args.keep_new:
        directory=Path(tempfile.mkdtemp(dir=args.directory,prefix='bench-')).resolve()
        note('directory',path=str(directory))
        run(args,directory)
    else:
        with tempfile.TemporaryDirectory(dir=args.directory,prefix='bench-') as root:run(args,Path(root).resolve())
