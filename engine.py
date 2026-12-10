"""Local Stockfish UCI interface. No shell, bounded search and execution time."""
import os, re, shutil, subprocess, threading, queue, time, hashlib, platform, tempfile, urllib.request, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LOCK=threading.Lock()
INSTALL_LOCK=threading.Lock()
START_LOCK=threading.Lock()
INSTALL_STATE={'phase':'idle','message':'Motor ainda não instalado.'}
ENGINE_INFO={'state':'unknown','name':'','path':''}
INFO_LOCK=threading.Lock()
INFO_KEY=None
SF_TAG='sf_19'
# Official release asset sizes and SHA-256 values for the pinned stable tag.
# Update these together with SF_TAG when changing the pinned engine version.
SF_WINDOWS_ASSETS={
    'stockfish-windows-x86-64-universal.zip':(81431614,'3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7'),
    'stockfish-windows-arm64-universal.zip':(80190536,'8372ad3f0d7276deb2c70f801f541ec7db463219fc6d9c7592864e542aa4f401'),
}
MAX_ENGINE=160*1024*1024
def engine_dir():
    local=os.environ.get('LOCALAPPDATA') if os.name=='nt' else None
    return Path(local)/'CAISSA'/'engine' if local else ROOT/'engine'

def windows_asset():
    arch=platform.machine().lower()
    if arch in ('amd64','x86_64'): arch='x86-64'
    elif arch in ('arm64','aarch64'): arch='arm64'
    else: raise RuntimeError('Arquitetura Windows não suportada pelo instalador automático.')
    return 'stockfish-windows-'+arch+'-universal.zip'
def request(url):
    if not url.startswith('https://'): raise ValueError('HTTPS obrigatório')
    r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CAISSA/0.5','Accept':'application/vnd.github+json'}),timeout=60)
    if not r.geturl().startswith('https://'):
        r.close()
        raise ValueError('Redirecionamento inseguro')
    return r
def install_windows():
    """Install the official stable engine without redistributing it in CAISSA updates."""
    if os.name!='nt': raise RuntimeError('Instalação automática disponível no Windows. Em Linux/macOS, instale Stockfish pelo sistema.')
    with INSTALL_LOCK:
        if binary(): return binary()
        INSTALL_STATE.update(phase='download',bytes=0,total=0,message='Preparando download do Stockfish 19 oficial…')
        try:
            name=windows_asset()
            size,digest=SF_WINDOWS_ASSETS[name]
            INSTALL_STATE.update(bytes=0,total=size)
            url='https://github.com/official-stockfish/Stockfish/releases/download/'+SF_TAG+'/'+name
            if not 0<size<=MAX_ENGINE: raise ValueError('Tamanho inesperado do motor')
            folder=engine_dir();folder.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='sf-',dir=folder) as tmp:
                tmp=Path(tmp);archive=tmp/'engine.zip';h=hashlib.sha256();n=0
                with request(url) as r, archive.open('wb') as out:
                    while True:
                        block=r.read(1024*1024)
                        if not block: break
                        n+=len(block)
                        if n>size: raise ValueError('Download excede tamanho declarado')
                        h.update(block);out.write(block)
                        INSTALL_STATE.update(bytes=n,total=size,message=f'Baixando Stockfish 19: {100*n/size:.1f}% · {n/1048576:.1f}/{size/1048576:.1f} MiB')
                if n!=size or h.hexdigest()!=digest: raise ValueError('SHA-256 ou tamanho do Stockfish incorreto')
                INSTALL_STATE.update(phase='verify',message='Verificando executável oficial…')
                with zipfile.ZipFile(archive) as z:
                    choices=[i for i in z.infolist() if not i.is_dir() and Path(i.filename).name.lower().startswith('stockfish') and i.filename.lower().endswith('.exe')]
                    if len(choices)!=1 or not 0<choices[0].file_size<=256*1024*1024: raise ValueError('Executável inesperado no ZIP oficial')
                    exe=tmp/'stockfish.exe'
                    with z.open(choices[0]) as src,exe.open('wb') as dst: shutil.copyfileobj(src,dst)
                result=subprocess.run([str(exe)],input='uci\nquit\n',text=True,capture_output=True,timeout=30,cwd=tmp,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if result.returncode or 'uciok' not in result.stdout or 'Stockfish 19' not in result.stdout: raise RuntimeError('Motor não passou na verificação UCI')
                target=folder/'stockfish.exe';os.replace(exe,target)
            INSTALL_STATE.update(phase='done',message='Stockfish 19 instalado e verificado.')
            return str(target)
        except Exception as e:
            INSTALL_STATE.update(phase='error',message='Instalação não concluída: '+str(e))
            raise
def verify_engine(path):
    """Check real UCI readiness, cached by executable identity."""
    global INFO_KEY
    p=Path(path).resolve()
    key=(str(p),p.stat().st_size,p.stat().st_mtime_ns)
    with INFO_LOCK:
        if INFO_KEY==key and ENGINE_INFO['state']=='ready':return dict(ENGINE_INFO)
        ENGINE_INFO.update(state='checking',name='',path=str(p))
        try:
            r=subprocess.run([str(p)],input='uci\nisready\nquit\n',text=True,capture_output=True,timeout=15,cwd=p.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            name=next((x[8:].strip() for x in r.stdout.splitlines() if x.startswith('id name ')), '')
            if r.returncode or 'uciok' not in r.stdout.splitlines() or 'readyok' not in r.stdout.splitlines() or not name.lower().startswith('stockfish'):
                raise RuntimeError('Executável não respondeu ao protocolo Stockfish UCI.')
            ENGINE_INFO.update(state='ready',name=name,path=str(p));INFO_KEY=key
            return dict(ENGINE_INFO)
        except Exception as exc:
            ENGINE_INFO.update(state='error',name='',path=str(p),error=str(exc));raise

def engine_info():
    return dict(ENGINE_INFO)

def start_install():
    with START_LOCK:
        if INSTALL_STATE['phase'] in ('download','verify'): return dict(INSTALL_STATE)
        existing=binary()
        if existing:
            INSTALL_STATE.update(phase='verify',message='Verificando comunicação com Stockfish…')
            def check():
                try:
                    info=verify_engine(existing);INSTALL_STATE.update(phase='done',message=info['name']+' disponível · offline')
                except Exception as exc: INSTALL_STATE.update(phase='error',message='Motor encontrado, mas indisponível: '+str(exc))
            threading.Thread(target=check,daemon=True).start()
            return dict(INSTALL_STATE)
        if os.name!='nt': return {'phase':'error','message':'Instale Stockfish pelo sistema operacional.'}
        if INSTALL_STATE['phase'] in ('download','verify'): return dict(INSTALL_STATE)
        INSTALL_STATE.update(phase='download',message='Preparando instalação…')
        def worker():
            try:
                path=install_windows();info=verify_engine(path);INSTALL_STATE.update(phase='done',message=info['name']+' disponível · offline')
            except Exception as exc:
                INSTALL_STATE.update(phase='error',message='Instalação não concluída: '+str(exc))
        threading.Thread(target=worker,daemon=True).start()
        return dict(INSTALL_STATE)
def binary():
    for folder in dict.fromkeys((engine_dir(),ROOT/'engine',ROOT)):
        if folder.exists():
            for p in sorted(folder.glob('stockfish*')):
                if p.is_file() and ((os.name=='nt' and p.suffix.lower()=='.exe') or (os.name!='nt' and os.access(p,os.X_OK))): return str(p)
    return shutil.which('stockfish') or ('/usr/games/stockfish' if Path('/usr/games/stockfish').is_file() else None)
def validate_fen(fen):
    if not isinstance(fen,str) or not re.fullmatch(r'[prnbqkPRNBQK1-8/]+ [wb] (?:-|K?Q?k?q?) (?:-|[a-h][36]) \d{1,6} \d{1,6}',fen): raise ValueError('FEN inválida')
    rows=fen.split()[0].split('/')
    if len(rows)!=8 or any(sum(int(x) if x.isdigit() else 1 for x in row)!=8 for row in rows) or fen.split()[0].count('K')!=1 or fen.split()[0].count('k')!=1: raise ValueError('FEN inválida')

# Serialize UCI access and keep one process warm across requests. A cancelled
# search destroys the process rather than allowing stale UCI messages to leak.
_SESSION=None
TABLEBASE_PATH=None
TABLEBASE_GENERATION=0
_PROGRESS_LOCK=threading.Lock()
_PROGRESS={}
_CANCEL_LOCK=threading.Lock()
_CANCELLED={}
def configure_tablebases(directory):
    global TABLEBASE_PATH,TABLEBASE_GENERATION
    TABLEBASE_PATH=str(Path(directory).resolve()) if directory else None
    TABLEBASE_GENERATION+=1

def progress_read(request_id):
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',request_id):raise ValueError('ID inválido')
    with _PROGRESS_LOCK:return _PROGRESS.get(request_id,{'status':'waiting','lines':[]})

def progress_write(request_id,**data):
    if not request_id:return
    with _PROGRESS_LOCK:
        if request_id in _PROGRESS:del _PROGRESS[request_id]
        while len(_PROGRESS)>=32:_PROGRESS.pop(next(iter(_PROGRESS)))
        _PROGRESS[request_id]=data

def cancel_search(request_id):
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',request_id):raise ValueError('ID de busca inválido')
    with _CANCEL_LOCK:
        now=time.monotonic()
        for key,stamp in list(_CANCELLED.items()):
            if now-stamp>600:_CANCELLED.pop(key,None)
        if len(_CANCELLED)>=1024:_CANCELLED.pop(next(iter(_CANCELLED)))
        _CANCELLED[request_id]=now
    return {'cancelled':True}
def check_cancel(request_id):
    if request_id is not None:
        with _CANCEL_LOCK:
            if request_id in _CANCELLED:raise InterruptedError('Busca cancelada')

class UCISession:
    def __init__(self,path):
        self.identity=(str(Path(path).resolve()),Path(path).stat().st_mtime_ns,Path(path).stat().st_size)
        self.p=subprocess.Popen([path],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1,cwd=Path(path).resolve().parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.q=queue.Queue();self.options={}
        def pump():
            try:
                for line in self.p.stdout:self.q.put(line.strip())
            finally:self.q.put(None)
        self.reader=threading.Thread(target=pump,name='CAISSA-UCI-reader',daemon=True);self.reader.start()
        try:self.send('uci');self.wait('uciok')
        except BaseException:self.close();raise
    def send(self,line):
        self.p.stdin.write(line+'\n');self.p.stdin.flush()
    def receive(self,end,request_id=None):
        while True:
            check_cancel(request_id)
            remaining=end-time.monotonic()
            if remaining<=0:raise TimeoutError('Stockfish excedeu o limite de segurança; profundidade não concluída')
            try:line=self.q.get(timeout=min(remaining,.15) if request_id else remaining)
            except queue.Empty:continue
            if line is None:raise RuntimeError('Stockfish encerrou inesperadamente')
            return line
    def wait(self,prefix,timeout=15,request_id=None):
        end=time.monotonic()+timeout
        while True:
            line=self.receive(end,request_id)
            if line.startswith(prefix):return line
    def configure(self,options,request_id):
        for key,value in options.items():
            if self.options.get(key)!=value:self.send('setoption name '+key+' value '+str(value))
        self.options=dict(options);self.send('isready');self.wait('readyok',request_id=request_id)
    def close(self):
        try:
            if self.p.poll() is None:self.p.kill()
            self.p.wait(timeout=5)
        finally:
            self.reader.join(timeout=5)
            for f in (self.p.stdin,self.p.stdout):
                if f:
                    try:f.close()
                    except OSError:pass
def close_session():
    global _SESSION
    if _SESSION is not None:
        session,_SESSION=_SESSION,None
        session.close()
import atexit
atexit.register(close_session)

def search_positions(fens,depth,multipv,skill,review=False,threads_requested=None,hash_requested=None,request_id=None,live=False,continuous=False):
    global _SESSION
    for fen in fens:validate_fen(fen)
    if request_id is not None and (not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',request_id)):raise ValueError('ID de busca inválido')
    check_cancel(request_id)
    if type(skill) is not int or not 0<=skill<=20:raise ValueError('Nível Stockfish inválido: use 0 a 20')
    if skill!=20 and multipv!=1:raise ValueError('Nível reduzido disponível apenas para jogar contra o motor')
    depth=max(8,min(40 if live else 22,int(depth)));multipv=int(multipv)
    if multipv not in (0,1,3,5,10,20):raise ValueError('Quantidade de variantes inválida')
    path=binary()
    if not path:raise RuntimeError('Stockfish indisponível. Confira a instalação nas configurações.')
    verify_engine(path)
    if live or request_id:
        deadline=time.monotonic()+8
        while not LOCK.acquire(timeout=.15):
            check_cancel(request_id)
            if time.monotonic()>=deadline:raise RuntimeError('Análise já em andamento')
    elif not LOCK.acquire(False):raise RuntimeError('Análise já em andamento')
    try:
        check_cancel(request_id)
        identity=(str(Path(path).resolve()),Path(path).stat().st_mtime_ns,Path(path).stat().st_size)
        reused=_SESSION is not None and _SESSION.p.poll() is None and _SESSION.identity==identity
        if not reused:
            close_session();_SESSION=UCISession(path)
        session=_SESSION
        threads=threads_requested if (review or live) and threads_requested is not None else max(1,min(8 if review else 4,(os.cpu_count() or 2)//2))
        hash_mb=hash_requested if (review or live) and hash_requested is not None else 256 if review else 128
        options={'Threads':threads,'Hash':hash_mb,'MultiPV':218 if multipv==0 else multipv,'Skill Level':skill,'UCI_ShowWDL':'true','SyzygyPath':TABLEBASE_PATH or '<empty>','SyzygyProbeLimit':7}
        # Reopen tables after installation changes, without mixing a running search.
        if getattr(session,'tb_generation',None)!=TABLEBASE_GENERATION:
            session.options.pop('SyzygyPath',None);session.tb_generation=TABLEBASE_GENERATION
        session.configure(options,request_id)
        budget=15000 if multipv==0 else 10000 if depth>=20 else 5000
        results=[]
        for fen in fens:
            check_cancel(request_id)
            session.send('position fen '+fen)
            session.send('go infinite' if continuous else 'go depth '+str(depth)+('' if review or live else ' movetime '+str(budget)))
            started=time.monotonic();end=started+(600 if continuous else 180 if review or live else 25);lines={};last_publish=0;tb_hits=0;nodes=0;nps=0;stable=[];stable_depth=0
            progress_write(request_id,status='running',fen=fen,lines=[],depth=0,tbhits=0)
            while True:
                try:line=session.receive(end,request_id)
                except TimeoutError:
                    if not continuous:raise
                    session.send('stop');end=time.monotonic()+10;continuous=False;continue
                if line.startswith('bestmove'):
                    results.append({'bestmove':line.split()[1],'lines':[lines[k] for k in sorted(lines)],'requested':multipv,'skill':skill,'engine':ENGINE_INFO['name'],'elapsed_ms':round((time.monotonic()-started)*1000),'threads':threads,'hash_mb':hash_mb,'target_depth':depth,'reused_process':reused,'tbhits':tb_hits,'nodes':nodes,'nps':nps})
                    progress_write(request_id,status='done',fen=fen,**results[-1])
                    break
                m=re.search(r'\bdepth (\d+).*?\bmultipv (\d+).*?\bscore (cp|mate) (-?\d+).*?\bpv (.+)',line)
                if m:
                    d,k,typ,score,pv=m.groups()
                    if ' lowerbound ' in line or ' upperbound ' in line:continue
                    item={'depth':int(d),'type':typ,'score':int(score),'pv':pv.split()}
                    wdl=re.search(r'\bwdl (\d+) (\d+) (\d+)',line)
                    if wdl:item['wdl']=[int(x) for x in wdl.groups()]
                    lines[int(k)]=item
                    for key in ('tbhits','nodes','nps'):
                        found=re.search(r'\b'+key+r' (\d+)',line)
                        if found:
                            if key=='tbhits':tb_hits=int(found[1])
                            elif key=='nodes':nodes=int(found[1])
                            else:nps=int(found[1])
                    if request_id:
                        # A completed iteration is a coherent MultiPV snapshot; show the first line immediately.
                        level=int(d);same=[lines[j] for j in sorted(lines) if lines[j]['depth']==level]
                        if int(k)==1 and (not stable or level>stable_depth):stable=[item];stable_depth=level
                        if level>=stable_depth and len(same)>=len(stable):stable=same;stable_depth=level
                        now=time.monotonic()
                        if now-last_publish>=.20:
                            progress_write(request_id,status='running',fen=fen,lines=stable,depth=stable_depth,tbhits=tb_hits,nodes=nodes,nps=nps,elapsed_ms=round((now-started)*1000));last_publish=now
        check_cancel(request_id)
        return results
    except BaseException as exc:
        prior=progress_read(request_id) if request_id else {}
        if request_id:progress_write(request_id,**{**prior,'status':'cancelled' if isinstance(exc,InterruptedError) else 'error'})
        # A cancelled search is stopped at the UCI boundary. A broken engine is replaced.
        if isinstance(exc,InterruptedError) and _SESSION is not None and prior.get('status')=='running':
            try:
                _SESSION.send('stop');_SESSION.wait('bestmove',timeout=3)
                _SESSION.send('isready');_SESSION.wait('readyok',timeout=3)
            except Exception:close_session()
        else:close_session()
        raise
    finally:LOCK.release()


def session_diagnostics():
    # No process memory guesses; report only observed resource counters.
    session=_SESSION
    if session is None:return {'active':False,'reader_threads':sum(t.name=='CAISSA-UCI-reader' for t in threading.enumerate())}
    try:
        return {'active':session.p.poll() is None,'pid':session.p.pid,'reader_threads':sum(t.name=='CAISSA-UCI-reader' for t in threading.enumerate()),'queued_lines':session.q.qsize(),'threads':session.options.get('Threads'),'hash_mb':session.options.get('Hash'),'busy':LOCK.locked()}
    except (OSError,AttributeError):return {'active':False}

def analyze(fen,depth=16,multipv=3,skill=20,request_id=None,live=False,continuous=False,threads=None,hash_mb=None):
    if live and (skill!=20 or not request_id):raise ValueError('Análise contínua requer força máxima e ID')
    if threads is not None and (type(threads) is not int or not 1<=threads<=min(16,os.cpu_count() or 1)):raise ValueError('Threads inválidas')
    if hash_mb is not None and (type(hash_mb) is not int or hash_mb not in (128,256,512,1024)):raise ValueError('Hash inválido')
    return search_positions([fen],depth,multipv,skill,threads_requested=threads,hash_requested=hash_mb,request_id=request_id,live=live,continuous=continuous and live)[0]

def analyze_batch(fens,depth=14,multipv=3,threads=None,hash_mb=None,request_id=None):
    """Reuse one process and transposition table. Full requested depth, no search-time cut."""
    if not isinstance(fens,list) or not 1<=len(fens)<=4:raise ValueError('Bloco de revisão deve ter 1 a 4 posições')
    if type(multipv) is not int or multipv not in (1,3):raise ValueError('Variantes de revisão inválidas')
    if threads is not None and (type(threads) is not int or not 1<=threads<=min(16,os.cpu_count() or 1)):raise ValueError('Quantidade de threads indisponível neste computador')
    if hash_mb is not None and (type(hash_mb) is not int or hash_mb not in (128,256,512,1024)):raise ValueError('Memória Hash inválida')
    return search_positions(fens,depth,multipv,20,review=True,threads_requested=threads,hash_requested=hash_mb,request_id=request_id)


def secondary_binary():
    """Explicitly user-installed trusted UCI executable; never downloaded or selected by HTTP path."""
    path=engine_dir()/('secondary-uci.exe' if os.name=='nt' else 'secondary-uci')
    return str(path.resolve()) if path.is_file() and (os.name=='nt' or os.access(path,os.X_OK)) else None

def compare_uci(fen,depth=16):
    """Independent parallel timed comparison; never alters the persistent review engine."""
    validate_fen(fen)
    if type(depth) is not int or not 8<=depth<=22:raise ValueError('Profundidade inválida')
    primary,secondary=binary(),secondary_binary()
    if not primary or not secondary:raise ValueError('Instale Stockfish e um motor UCI confiável como secondary-uci na pasta '+str(engine_dir()))
    try:
        import chess
        import chess.engine
    except ImportError:raise ValueError('A comparação exige python-chess')
    board=chess.Board(fen)
    if not board.is_valid() or board.is_game_over():raise ValueError('Posição inválida ou encerrada')
    if not LOCK.acquire(False):raise ValueError('Encerre a análise contínua antes de comparar motores')
    def run(label,path):
        proc=None
        try:
            proc=chess.engine.SimpleEngine.popen_uci([path],timeout=10,cwd=str(Path(path).resolve().parent))
            options={}
            if 'Threads' in proc.options:options['Threads']=1
            if 'Hash' in proc.options:
                option=proc.options['Hash']
                options['Hash']=max(option.min or 1,min(option.max or 128,128))
            if options:proc.configure(options)
            info=proc.analyse(board.copy(),chess.engine.Limit(time=5,depth=depth))
            score=info.get('score')
            point=score.pov(board.turn) if score else None
            pv=[m.uci() for m in info.get('pv',[])[:30]]
            return {'label':label,'name':str(proc.id.get('name',label))[:120],'depth':info.get('depth'),'cp':point.score() if point else None,'mate':point.mate() if point else None,'pv':pv}
        except Exception as exc:return {'label':label,'error':str(exc)[:300]}
        finally:
            if proc is not None:
                try:proc.quit()
                except Exception:proc.close()
    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks=[pool.submit(run,label,path) for label,path in [('Stockfish',primary),('Motor secundário',secondary)]]
            return {'engines':[task.result() for task in tasks],'target_depth':depth,'seconds_per_engine':5}
    finally:LOCK.release()
