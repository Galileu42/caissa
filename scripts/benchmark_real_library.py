"""Read-only benchmark of a real Caissa games.sqlite; no writes, no player data exported."""
import argparse
import json
import io
import logging
from pathlib import Path
import sqlite3
import time
from contextlib import closing

def benchmark(path,player=None,verify_sample=0,quick_check=False):
    if not path.is_file():raise FileNotFoundError(path)
    if not 0<=verify_sample<=10000:raise ValueError("Amostra deve ter entre 0 e 10000 partidas")
    results={}
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as c:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        def run(label,sql,args=()):
            start=time.perf_counter();cpu=time.process_time()
            rows=c.execute(sql,args).fetchall()
            results[label]={'seconds':round(time.perf_counter()-start,6),'cpu_seconds':round(time.process_time()-cpu,6),'rows':len(rows)}
            return rows
        total=run('count','SELECT COUNT(*) FROM games')[0][0]
        run('recent_page','SELECT id,date FROM games ORDER BY date DESC,id DESC LIMIT 30')
        run('deep_page','SELECT id,date FROM games ORDER BY date DESC,id DESC LIMIT 30 OFFSET ?',(max(0,min(total-30,100000)),))
        if player:
            run('exact_player','SELECT id FROM games WHERE white=? OR black=? ORDER BY date DESC,id DESC LIMIT 30',(player,player))
        run('coverage','SELECT folder,COUNT(*) FROM games GROUP BY folder')
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ('catalogue_meta','catalogue_indexed','catalogue_pace','catalogue_fide'):
            if table in tables:results[table+'_count']=run(table,'SELECT COUNT(*) FROM '+table)[0][0]
        result={'games':total,'database_bytes':path.stat().st_size,'queries':results,'scope':'Read-only library; record count is not proof of real tournament provenance.'}
        if quick_check:
            result['quick_check_ok']=run('quick_check','PRAGMA quick_check')==[('ok',)]
        if verify_sample:
            import chess.pgn
            # Evenly spaced ID probes avoid OFFSET scans and do not export game data.
            # This is a deterministic ID-range sample, not a random estimate of validity.
            low,high=c.execute('SELECT MIN(id),MAX(id) FROM games').fetchone()
            ids=set();valid=invalid=empty=missing_shared=0
            begin=time.perf_counter()
            prior_level=logging.getLogger('chess.pgn').level
            logging.getLogger('chess.pgn').setLevel(logging.CRITICAL)
            try:
                for i in range(min(total,verify_sample)):
                    pivot=low+(high-low)*i//max(1,min(total,verify_sample)-1)
                    row=c.execute('SELECT id,pgn FROM games WHERE id>=? ORDER BY id LIMIT 1',(pivot,)).fetchone()
                    if not row or row[0] in ids:continue
                    gid,pgn=row;ids.add(gid)
                    if pgn in ('','CAISSA_SHARED_PGN_V1'):
                        shared=None
                        if {'game_shared_pgn','game_shared_moves'}<=tables:
                            shared=c.execute('SELECT r.header,b.body FROM game_shared_pgn r JOIN game_shared_moves b ON b.key=r.key WHERE r.game_id=?',(gid,)).fetchone()
                        if shared:pgn=shared[0]+shared[1]
                        elif pgn=='CAISSA_SHARED_PGN_V1':missing_shared+=1;continue
                    if not pgn.strip():empty+=1;continue
                    try:
                        stream=io.StringIO(pgn);game=chess.pgn.read_game(stream)
                        if not game or game.errors or not game.board().is_valid():invalid+=1;continue
                        board=game.board();plies=0
                        for move in game.mainline_moves():
                            if move not in board.legal_moves:raise ValueError('illegal move')
                            board.push(move);plies+=1
                        if not plies:empty+=1
                        elif chess.pgn.read_game(stream) is not None:invalid+=1
                        else:valid+=1
                    except (ValueError,TypeError,AssertionError):invalid+=1
            finally:logging.getLogger('chess.pgn').setLevel(prior_level)
            result['pgn_sample']={'requested':verify_sample,'checked':len(ids),'legal_nonempty':valid,'invalid':invalid,'empty':empty,'missing_shared':missing_shared,'seconds':round(time.perf_counter()-begin,6),'method':'Evenly spaced ID probes; not a provenance audit or population-validity estimate.'}
        return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('database',type=Path);p.add_argument('--player');p.add_argument('--verify-sample',type=int,default=0);p.add_argument('--quick-check',action='store_true');a=p.parse_args()
    print(json.dumps(benchmark(a.database,a.player,a.verify_sample,a.quick_check),indent=2))
