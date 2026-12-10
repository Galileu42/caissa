import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine
if os.name=='nt':
    engine.install_windows()
assert engine.binary(), 'Stockfish ausente'
info=engine.verify_engine(engine.binary())
assert info['state']=='ready' and info['name'].lower().startswith('stockfish')
assert engine.verify_engine(engine.binary())==info
fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
r=engine.analyze(fen,8,0)
assert len({x['pv'][0] for x in r['lines']})==20, r
assert r['bestmove'] in {x['pv'][0] for x in r['lines']}
assert len(engine.analyze(fen,8,3)['lines'])==3
assert r['engine']==info['name'] and r['elapsed_ms']>=0
for skill in (0,8,20):
    move=engine.analyze(fen,8,1,skill)
    assert move['skill']==skill and move['bestmove'] in {x['pv'][0] for x in r['lines']}
for skill in (-1,21,True,'8'):
    try: engine.analyze(fen,8,1,skill)
    except ValueError: pass
    else: raise AssertionError('Invalid level accepted')
print('Stockfish real: 20 lances iniciais e MultiPV 3 OK')

batch=engine.analyze_batch([fen,fen.replace(' w ',' b ')],8,3)
assert len(batch)==2 and all(len(x['lines'])==3 and x['target_depth']==8 and x['lines'][0]['depth']>=8 for x in batch)
try: engine.analyze_batch([fen]*5,8,3)
except ValueError: pass
else: raise AssertionError('Unbounded batch')

assert all('wdl' in x and sum(x['wdl'])==1000 for x in batch[0]['lines'])
try: engine.analyze_batch([fen],8,3,threads=0)
except ValueError: pass
else: raise AssertionError('Invalid threads')

# Same UCI subprocess survives successful searches; cancelled IDs cannot run.
first=engine.analyze_batch([fen],8,3)
second=engine.analyze_batch([fen],8,3)
assert second[0]['reused_process']
pid=engine._SESSION.p.pid
assert engine.analyze_batch([fen],8,3)[0]['reused_process']
assert engine._SESSION.p.pid==pid
engine.cancel_search('test-pre-cancel')
try:engine.analyze_batch([fen],8,3,request_id='test-pre-cancel')
except InterruptedError:pass
else:raise AssertionError('Cancelled search was executed')
assert engine.analyze_batch([fen],8,3,request_id='test-fresh')[0]['bestmove']
import threading,time
out=[]
def deep_search():
    try:engine.analyze_batch([fen],22,3,request_id='test-active-cancel')
    except InterruptedError:out.append('cancelled')
    except Exception as e:out.append(str(e))
    else:out.append('completed')
worker=threading.Thread(target=deep_search);worker.start()
deadline=time.monotonic()+5
while not engine.LOCK.locked() and worker.is_alive() and time.monotonic()<deadline:time.sleep(.005)
engine.cancel_search('test-active-cancel')
worker.join(15)
assert not worker.is_alive(), 'Cancelled search did not stop'
assert out==['cancelled'],out
assert engine.analyze_batch([fen],8,3,request_id='test-after-cancel')[0]['bestmove']
engine.close_session()
assert engine._SESSION is None
print('Persistent UCI and targeted cancellation OK')


# Stress repeated calls and verify no accumulation of worker threads.
import tracemalloc
tracemalloc.start()
engine.analyze_batch([fen],8,1,threads=1,hash_mb=128)
pid=engine._SESSION.p.pid
base,_=tracemalloc.get_traced_memory()
for i in range(40):
    result=engine.analyze_batch([fen],8,1,threads=1,hash_mb=128)
    assert result[0]['bestmove'] and engine._SESSION.p.pid==pid
    assert engine.session_diagnostics()['reader_threads']==1
    assert engine.session_diagnostics()['queued_lines']<100
after,peak=tracemalloc.get_traced_memory()
assert after-base<2*1024*1024,(base,after,peak)
engine.close_session()
assert engine.session_diagnostics()['reader_threads']==0
tracemalloc.stop()
print('40 real searches: reused PID, one reader, bounded Python allocations, cleanup OK')


# Progressive analysis actually emits snapshots before completion and preserves responsiveness.
out=[]
def live_search():
    try:engine.analyze(fen,22,3,request_id='live-progress-test',live=True,continuous=True,threads=1,hash_mb=128)
    except InterruptedError:out.append('cancelled')
    except Exception as e:out.append(str(e))
worker=threading.Thread(target=live_search);worker.start()
deadline=time.monotonic()+15
while time.monotonic()<deadline:
    snapshot=engine.progress_read('live-progress-test')
    if snapshot.get('lines'):break
    time.sleep(.05)
assert snapshot.get('status')=='running' and snapshot['lines'] and snapshot['fen']==fen,snapshot
assert worker.is_alive()
pid=engine._SESSION.p.pid
engine.cancel_search('live-progress-test');worker.join(15)
assert not worker.is_alive() and out==['cancelled'],out
assert engine.progress_read('live-progress-test')['status']=='cancelled'
assert engine.analyze_batch([fen],8,1)[0]['bestmove']
assert engine._SESSION.p.pid==pid
engine.close_session()
print('Continuous analysis: real provisional scores, cancel, same PID, next position OK')


# Two independent real UCI processes; same Stockfish binary stands in for a secondary.
# This verifies plumbing, not compatibility with every third-party engine.
from unittest.mock import patch
with patch.object(engine,'secondary_binary',return_value=engine.binary()):
    comparison=engine.compare_uci(fen,8)
    assert len(comparison['engines'])==2,comparison
    assert all('error' not in x and x['pv'] and x['depth']>=1 for x in comparison['engines']),comparison
assert not engine.LOCK.locked()
assert engine.analyze_batch([fen],8,1)[0]['bestmove']
engine.close_session()
print('Two real UCI processes and normal analysis after comparison OK')
