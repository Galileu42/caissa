"""Synthetic library benchmark: creates a disposable SQLite database, never user data."""
import argparse
from pathlib import Path
import sys
import tempfile
import time
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import server

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rows',type=int,default=1000000)
    parser.add_argument('--directory',type=Path,help='Existing directory on the disk to benchmark; temporary database only')
    args=parser.parse_args()
    if not 100<=args.rows<=13000000:parser.error('rows must be 100..13000000')
    original=server.DATA
    with tempfile.TemporaryDirectory(prefix='caissa-benchmark-',dir=args.directory) as directory:
        server.DATA=Path(directory)
        try:
            start=time.perf_counter()
            with closing(server.game_library_conn()) as c:
                with c:
                    c.executemany('INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',((str(i),'Histórico · PGN','Player '+str(i%1000),'Opponent '+str(i%317),'Tournament '+str(i%257),f'{1900+i%127:04d}.{1+i%12:02d}.{1+i%28:02d}','1-0','') for i in range(args.rows)))
            print(f'{args.rows:,} synthetic rows loaded in {time.perf_counter()-start:.3f}s',flush=True)
            start=time.perf_counter()
            with closing(server.game_library_conn()) as c:server.library_search_indexes(c)
            print(f'Search indexes built in {time.perf_counter()-start:.3f}s',flush=True)
            start=time.perf_counter()
            while server.discovery_batch(100000):pass
            print(f'Discovery catalogue built in {time.perf_counter()-start:.3f}s',flush=True)
            for label,query in [('event discovery',lambda:server.library_events({'q':['Tournament 42']})),('event/year',lambda:server.library_query({'event':['Tournament 42'],'year':['2020'],'sort':['recent']})),('name discovery',lambda:server.library_players({'q':['Player 42']})),('exact player',lambda:server.library_query({'player_exact':['Player 42'],'sort':['recent']})),('unfiltered page',lambda:server.library_query({'sort':['recent']}))]:
                start=time.perf_counter()
                result=query()
                elapsed=time.perf_counter()-start
                if label=='name discovery':assert result['complete'] and any(x['name']=='Player 42' and x['games']==sum(1 for i in range(42,args.rows,1000)) for x in result['rows'])
                if label=='event discovery':assert result['complete'] and result['rows']
                if label=='exact player':assert result['total']==sum(1 for i in range(args.rows) if i%1000==42)
                if label=='unfiltered page':assert result['total']==args.rows
                print(f'{label}: {elapsed:.3f}s; {len(result["rows"])} returned',flush=True)
            # Include realistic equivalence groups in an indexed subset while
            # retaining the requested total row count.
            sample=min(args.rows,10000)
            with closing(server.game_library_conn()) as c:
                server.catalogue_schema(c)
                with c:
                    c.executemany("INSERT INTO catalogue_meta VALUES(?,?,?,?,?,?,?,?,?,?)",((i+1,'a','b',2020,2400,2400,'C20','',format(i//2,'064x'),80) for i in range(sample)))
                    c.execute("UPDATE games SET date='2020.01.01' WHERE id<=?",(sample,))
            start=time.perf_counter()
            grouped=server.library_query({'distinct':['1'],'sort':['recent']})
            assert grouped['total']==args.rows-sample//2,grouped['total']
            assert len(grouped['rows'])==min(30,grouped['total'])
            print(f'Grouped initial page ({sample:,} indexed records): {time.perf_counter()-start:.3f}s; {grouped["total"]:,} distinct',flush=True)
            print(f'SQLite main file: {server.game_library_path().stat().st_size:,} bytes',flush=True)
            print('Synthetic metadata only: does not benchmark PGN parsing, position indexing, Stockfish or device RAM.',flush=True)
        finally:server.DATA=original

if __name__=='__main__':main()
