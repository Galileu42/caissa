"""Explicitly trusted HTTPS release feed, verified package staging, local ZIP staging."""
import hashlib, io, json, os, re, shutil, tempfile, urllib.request, zipfile, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent; DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
CONFIG=DATA/'update-config.json'; PENDING=DATA/'pending-update.zip'; MAX=25*1024*1024
UPDATE_LOCK=threading.RLock()
DOWNLOAD_STATE={'phase':'idle','bytes':0,'total':0}
DOWNLOAD_URL=None

def download_status():return dict(DOWNLOAD_STATE)
FILES={'server.py','app.js','chess.js','style.css','index.html','demo.csv','README.md','INICIAR_WINDOWS.bat','launcher.py','updates.py','engine.py','training.js','version.json','test.js','test_server.py','test_training.js','test_updates.py'}
REQUIRED={'server.py','app.js','chess.js','style.css','index.html','demo.csv','launcher.py','updates.py','engine.py','training.js','version.json'}
def version(): return json.loads((ROOT/'version.json').read_text())['version']
def ver(s):
    if not isinstance(s,str) or not re.fullmatch(r'\d+\.\d+\.\d+',s): raise ValueError('Versão inválida')
    return tuple(map(int,s.split('.')))
DEFAULT_FEED='https://github.com/Galileu42/caissa/releases/latest/download/manifest.json'
def config(): return json.loads(CONFIG.read_text()) if CONFIG.exists() else {'url':DEFAULT_FEED}
def save_config(url):
    if url and not url.startswith('https://'): raise ValueError('Use uma URL HTTPS de um canal confiável.')
    CONFIG.write_text(json.dumps({'url':url}),encoding='utf-8')
def get(url,limit):
    if not url.startswith('https://'): raise ValueError('HTTPS obrigatório')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Caissa/0.4'}),timeout=30) as r:
        if not r.geturl().startswith('https://'): raise ValueError('Redirecionamento inseguro')
        if url==DOWNLOAD_URL and DOWNLOAD_STATE['phase']=='download':
            try:total=int(r.headers.get('Content-Length') or 0)
            except (TypeError,ValueError):total=0
            DOWNLOAD_STATE.update(bytes=0,total=total if 0<total<=limit else 0)
            chunks=[];size=0
            while size<=limit:
                block=r.read(min(256*1024,limit+1-size))
                if not block:break
                size+=len(block);chunks.append(block);DOWNLOAD_STATE.update(bytes=size)
            data=b''.join(chunks)
        else:data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Arquivo excede limite')
    return data
def pending_info():
    if not PENDING.exists(): return None
    try:
        v,_=inspect(PENDING.read_bytes())
        return {'version':v,'pending':True,'available':False}
    except (ValueError,OSError,KeyError,zipfile.BadZipFile,RuntimeError):
        os.replace(PENDING,PENDING.with_name('rejected-update.zip'))
        return None

def manifest():
    with UPDATE_LOCK:
        pending=pending_info()
        if pending: return {'configured':bool(config().get('url','')),'current':version(),**pending}
        return remote_manifest()

def remote_manifest():
    url=config().get('url','')
    if not url: return {'configured':False,'current':version(),'available':False,'pending':PENDING.exists()}
    d=json.loads(get(url,65536)); v=d['version']; digest=d['sha256']; target=d['url']
    if not re.fullmatch('[a-fA-F0-9]{64}',digest) or not target.startswith('https://'): raise ValueError('Manifesto inválido')
    return {'configured':True,'current':version(),'version':v,'url':target,'sha256':digest,'available':ver(v)>ver(version()),'pending':PENDING.exists(),'notes':str(d.get('notes',''))[:2000]}
def inspect(raw,expected=None):
    if len(raw)>MAX: raise ValueError('ZIP grande demais')
    out={}; total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for i in z.infolist():
            if i.is_dir(): continue
            parts=i.filename.split('/')
            if len(parts)==2 and parts[0]=='Caissa': name=parts[1]
            elif len(parts)==1: name=parts[0]
            else: raise ValueError('Caminho não autorizado no ZIP')
            if name not in FILES or name in out: raise ValueError('Arquivo não autorizado ou duplicado: '+name)
            total+=i.file_size
            if total>MAX: raise ValueError('Conteúdo descomprimido grande demais')
            out[name]=z.read(i)
    if not REQUIRED.issubset(out): raise ValueError('Pacote incompleto')
    v=json.loads(out['version.json'])['version']
    if ver(v)<=ver(version()) or (expected and v!=expected): raise ValueError('Pacote não é uma versão mais recente válida')
    return v,out
def stage(raw,expected=None):
    with UPDATE_LOCK:
        pending=pending_info()
        if pending: return {**pending,'already_downloaded':True}
        v,_=inspect(raw,expected); temp=PENDING.with_suffix('.tmp');temp.write_bytes(raw);os.replace(temp,PENDING);return {'version':v,'pending':True}
def download():
    global DOWNLOAD_URL
    with UPDATE_LOCK:
        pending=pending_info()
        if pending: return {**pending,'already_downloaded':True}
        d=remote_manifest()
        if not d['available']: raise ValueError('Nenhuma atualização disponível')
        DOWNLOAD_URL=d['url'];DOWNLOAD_STATE.update(phase='download',bytes=0,total=0)
        try:
            raw=get(d['url'],MAX)
            DOWNLOAD_STATE.update(phase='verify',bytes=len(raw),total=len(raw))
            if hashlib.sha256(raw).hexdigest()!=d['sha256'].lower(): raise ValueError('SHA-256 incorreto; download rejeitado')
            result=stage(raw,d['version']);DOWNLOAD_STATE.update(phase='done');return result
        except Exception:
            DOWNLOAD_STATE.update(phase='error');raise
        finally:DOWNLOAD_URL=None

def previous_version():
    backup=DATA/'previous-version'
    try:
        files={n:(backup/n).read_bytes() for n in REQUIRED}
        v=json.loads(files['version.json'])['version']
        if ver(v)>=ver(version()):return None
        return v
    except (OSError,ValueError,KeyError):return None

def ensure_library_rollback_compatible(target):
    # Older releases cannot reconstruct shared PGNs and may misread originals.
    if ver(target)>=(1,50,4):return
    import sqlite3
    from contextlib import closing
    directories=[DATA]
    local=os.environ.get('LOCALAPPDATA') if os.name=='nt' else None
    if local:directories.append(Path(local)/'CAISSA'/'library')
    for directory in directories:
        pointer=directory/'library-location.json'
        path=directory/'games.sqlite'
        if pointer.exists():
            path=Path(json.loads(pointer.read_text(encoding='utf-8'))['path'])
            if not path.is_absolute() or not path.is_file():
                raise ValueError('Reconecte a biblioteca externa antes de retornar a uma versão antiga.')
        if not path.is_file():continue
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as c:
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='game_shared_pgn'").fetchone() and c.execute('SELECT 1 FROM game_shared_pgn LIMIT 1').fetchone():
                raise ValueError('Esta biblioteca usa PGNs compartilhados. Retorno para versão anterior à 1.50.4 bloqueado para preservar as partidas.')

def rollback_previous():
    """Offline only, explicit launcher command. Keep data and current version backup."""
    with UPDATE_LOCK:
        v=previous_version()
        if not v:raise ValueError('Nenhuma versão anterior completa disponível')
        if PENDING.exists():raise ValueError('Há uma atualização pendente; remova-a pelo fluxo normal antes de retornar')
        ensure_library_rollback_compatible(v)
        source=DATA/'previous-version'
        files={n:(source/n).read_bytes() for n in FILES if (source/n).is_file()}
        if not REQUIRED.issubset(files):raise ValueError('Backup incompleto')
        before={n:(ROOT/n).read_bytes() if (ROOT/n).is_file() else None for n in files}
        target=DATA/('rollback-from-'+version())
        target.mkdir(exist_ok=True)
        for n,b in before.items():
            if b is not None:(target/n).write_bytes(b)
        try:
            for n,b in files.items():
                tmp=ROOT/(n+'.rollback');tmp.write_bytes(b);os.replace(tmp,ROOT/n)
            return v
        except Exception:
            for n,b in before.items():
                if b is None:(ROOT/n).unlink(missing_ok=True)
                else:
                    tmp=ROOT/(n+'.rollback');tmp.write_bytes(b);os.replace(tmp,ROOT/n)
            raise

def apply_pending():
    if not pending_info(): return None
    v,files=inspect(PENDING.read_bytes()); backup=DATA/'previous-version'; backup.mkdir(exist_ok=True)
    before={n:(ROOT/n).read_bytes() if (ROOT/n).exists() else None for n in files}
    try:
        for n,b in before.items():
            if b is not None: (backup/n).write_bytes(b)
        for n,b in files.items():
            tmp=ROOT/(n+'.new');tmp.write_bytes(b);os.replace(tmp,ROOT/n)
        PENDING.unlink();return v
    except Exception:
        for n,b in before.items():
            if b is None: (ROOT/n).unlink(missing_ok=True)
            else: (ROOT/n).write_bytes(b)
        raise
