"""Local Stockfish UCI interface. No shell, bounded search and execution time."""
import os, re, shutil, subprocess, threading, queue, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LOCK=threading.Lock()
def binary():
    for folder in (ROOT/'engine',ROOT):
        if folder.exists():
            for p in sorted(folder.glob('stockfish*')):
                if p.is_file() and ((os.name=='nt' and p.suffix.lower()=='.exe') or (os.name!='nt' and os.access(p,os.X_OK))): return str(p)
    return shutil.which('stockfish') or ('/usr/games/stockfish' if Path('/usr/games/stockfish').is_file() else None)
def analyze(fen,depth=16):
    if not isinstance(fen,str) or not re.fullmatch(r'[prnbqkPRNBQK1-8/]+ [wb] (?:-|K?Q?k?q?) (?:-|[a-h][36]) \d{1,6} \d{1,6}',fen): raise ValueError('FEN inválida')
    rows=fen.split()[0].split('/')
    if len(rows)!=8 or any(sum(int(x) if x.isdigit() else 1 for x in row)!=8 for row in rows) or fen.split()[0].count('K')!=1 or fen.split()[0].count('k')!=1: raise ValueError('FEN inválida')
    path=binary()
    if not path: raise RuntimeError('Stockfish não instalado. Baixe o executável oficial e coloque-o na pasta engine.')
    if not LOCK.acquire(False): raise RuntimeError('Análise já em andamento')
    p=None
    try:
        p=subprocess.Popen([path],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        q=queue.Queue()
        def pump():
            for line in p.stdout: q.put(line.strip())
            q.put(None)
        threading.Thread(target=pump,daemon=True).start()
        def send(s): p.stdin.write(s+'\n');p.stdin.flush()
        def wait(prefix,timeout=10):
            end=time.monotonic()+timeout
            while True:
                line=q.get(timeout=max(.01,end-time.monotonic()))
                if line is None: raise RuntimeError('Stockfish encerrou inesperadamente')
                if line.startswith(prefix): return line
                if time.monotonic()>end: raise TimeoutError('Stockfish não respondeu')
        send('uci');wait('uciok');send('setoption name Threads value 2');send('setoption name Hash value 128');send('setoption name MultiPV value 3');send('isready');wait('readyok');send('position fen '+fen);send('go depth '+str(max(8,min(22,int(depth))))+' movetime 5000')
        lines={};end=time.monotonic()+12
        while time.monotonic()<end:
            line=q.get(timeout=max(.01,end-time.monotonic()))
            if line is None: raise RuntimeError('Stockfish encerrou inesperadamente')
            if line.startswith('bestmove'): return {'bestmove':line.split()[1],'lines':[lines[k] for k in sorted(lines)]}
            m=re.search(r'\bdepth (\d+).*?\bmultipv (\d+).*?\bscore (cp|mate) (-?\d+).*?\bpv (.+)',line)
            if m:
                d,k,typ,score,pv=m.groups();lines[int(k)]={'depth':int(d),'type':typ,'score':int(score),'pv':pv.split()}
        raise TimeoutError('Análise excedeu o limite')
    finally:
        if p:
            p.kill() if p.poll() is None else None
            p.wait(timeout=5)
        LOCK.release()
