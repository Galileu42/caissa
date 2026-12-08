import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine
if os.name=='nt':
    engine.install_windows()
assert engine.binary(), 'Stockfish ausente'
fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
r=engine.analyze(fen,8,0)
assert len({x['pv'][0] for x in r['lines']})==20, r
assert r['bestmove'] in {x['pv'][0] for x in r['lines']}
assert len(engine.analyze(fen,8,3)['lines'])==3
print('Stockfish real: 20 lances iniciais e MultiPV 3 OK')
