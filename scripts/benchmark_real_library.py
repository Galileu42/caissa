"""Read-only benchmark of a real Caissa games.sqlite; no writes, no player data exported."""
import argparse
import json
from pathlib import Path
import sqlite3
import time
from contextlib import closing

def benchmark(path,player=None):
    if not path.is_file():raise FileNotFoundError(path)
    results={}
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as c:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        def run(label,sql,args=()):
            start=time.perf_counter()
            rows=c.execute(sql,args).fetchall()
            results[label]={'seconds':round(time.perf_counter()-start,6),'rows':len(rows)}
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
        return {'games':total,'database_bytes':path.stat().st_size,'queries':results,'scope':'Real metadata queries only; no PGN parsing, engine or write-throughput measurements.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('database',type=Path);p.add_argument('--player');a=p.parse_args()
    print(json.dumps(benchmark(a.database,a.player),indent=2))
