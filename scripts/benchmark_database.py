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
    args=parser.parse_args()
    if not 100<=args.rows<=5000000:parser.error('rows must be 100..5000000')
    original=server.DATA
    with tempfile.TemporaryDirectory(prefix='caissa-benchmark-') as directory:
        server.DATA=Path(directory)
        try:
            start=time.perf_counter()
            with closing(server.game_library_conn()) as c:
                with c:
                    c.executemany('INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',((str(i),'Histórico · PGN','Player '+str(i%1000),'Opponent '+str(i%317),'Synthetic','2020.01.01','1-0','') for i in range(args.rows)))
            print(f'{args.rows:,} synthetic rows loaded in {time.perf_counter()-start:.3f}s',flush=True)
            for label,query in [('name discovery',lambda:server.library_players({'q':['Player 42']})),('exact player',lambda:server.library_query({'player_exact':['Player 42'],'sort':['recent']})),('unfiltered page',lambda:server.library_query({'sort':['recent']}))]:
                start=time.perf_counter()
                result=query()
                elapsed=time.perf_counter()-start
                if label=='exact player':assert result['total']==sum(1 for i in range(args.rows) if i%1000==42)
                if label=='unfiltered page':assert result['total']==args.rows
                print(f'{label}: {elapsed:.3f}s; {len(result["rows"])} returned',flush=True)
            print('Synthetic metadata only: does not benchmark PGN parsing, position indexing, Stockfish or device RAM.',flush=True)
        finally:server.DATA=original

if __name__=='__main__':main()
