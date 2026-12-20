"""Caissa: local-only server; data import is atomic, progress remains local."""
import csv, io, json, sqlite3, threading, urllib.request, urllib.error, webbrowser, argparse, os, sys, shutil, re, time
import updates, engine
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
PROFILE=DATA/'profile.sqlite'; PROFILE_LOCK=threading.Lock()
DB=DATA/'puzzles.sqlite'; TEMP=DATA/'import.sqlite'; ARCHIVE=DATA/'lichess_db_puzzle.csv.zst'
URL='https://database.lichess.org/lichess_db_puzzle.csv.zst'
LOCK=threading.Lock(); job={'phase':'idle','rows':0,'message':''}
MIN_FREE=15*1024**3
ACTIVE_PHASES=('download','import','indexing','verify')
AUTO_RESTART=False
RESTART_REQUESTED=threading.Event()

def request_restart():
    if not AUTO_RESTART: return {'accepted':False,'reason':'launcher'}
    with updates.UPDATE_LOCK:
        if not updates.pending_info(): raise ValueError('Nenhum pacote validado para instalar')
        RESTART_REQUESTED.set()
    return {'accepted':True}

def use_permanent_library(root=ROOT, localappdata=None):
    """Migrate existing local files once; never overwrite or delete the original."""
    global DATA, DB, TEMP, ARCHIVE, PROFILE
    legacy=root/'data'
    if localappdata is None:
        localappdata=os.environ.get('LOCALAPPDATA') if os.name=='nt' else None
    if not localappdata: return
    target=Path(localappdata)/'CAISSA'/'library'
    target.mkdir(parents=True,exist_ok=True)
    for name in ('puzzles.sqlite','profile.sqlite','games.sqlite','review-cache.sqlite','lichess_db_puzzle.csv.zst'):
        if name=='games.sqlite' and (target/'library-location.json').exists():continue
        src,dst=legacy/name,target/name
        if src.is_file() and not dst.exists():
            temp=dst.with_name(dst.name+'.migration')
            try:
                if name.endswith('.sqlite'):
                    with closing(sqlite3.connect(src)) as source, closing(sqlite3.connect(temp)) as output:
                        source.backup(output)
                else: shutil.copy2(src,temp)
                os.replace(temp,dst)
            finally: temp.unlink(missing_ok=True)
    DATA=target; DB=target/'puzzles.sqlite'; TEMP=target/'import.sqlite'; ARCHIVE=target/'lichess_db_puzzle.csv.zst'; PROFILE=target/'profile.sqlite'

def setjob(**kw):
    with LOCK: job.update(kw)

def connect(path=None):
    c=sqlite3.connect(DB if path is None else path,timeout=30); c.row_factory=sqlite3.Row; return c

def tags_for(fen,moves,tags):
    board=[]
    for x in fen.split()[0]:
        if x=='/': continue
        board.extend(['.']*int(x) if x.isdigit() else [x])
    m=moves.split()[1]; i=(8-int(m[1]))*8+ord(m[0])-97
    if board[i].lower()=='n': tags+=' knightMove'
    return ' '.join(sorted(set(tags.split())))

@contextmanager
def reader(path):
    if str(path).endswith('.zst'):
        try:
            import zstandard as zstd
        except ImportError:
            raise RuntimeError('Instale a dependência: python -m pip install zstandard')
        with open(path,'rb') as src, zstd.ZstdDecompressor().stream_reader(src) as stream, io.TextIOWrapper(stream,encoding='utf-8',newline='') as txt: yield csv.DictReader(txt)
    else:
        with open(path,encoding='utf-8-sig',newline='') as txt: yield csv.DictReader(txt)

def build(path,target,report=False):
    if target.exists(): target.unlink()
    c=connect(target)
    try:
        c.executescript('''PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=FILE;
        CREATE TABLE puzzles(id TEXT PRIMARY KEY, fen TEXT NOT NULL, moves TEXT NOT NULL, rating INTEGER NOT NULL, popularity INTEGER, themes TEXT, game TEXT, openings TEXT);
        CREATE TABLE tags(tag TEXT NOT NULL,rating INTEGER NOT NULL,id TEXT NOT NULL);
        CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);''')
        count=0; batch=[]; tagbatch=[]
        def flush():
            c.executemany('INSERT INTO puzzles VALUES(?,?,?,?,?,?,?,?)',batch); c.executemany('INSERT INTO tags VALUES(?,?,?)',tagbatch); c.commit(); batch.clear(); tagbatch.clear()
        with reader(path) as rows:
            if not {'PuzzleId','FEN','Moves','Rating','Themes'}.issubset(rows.fieldnames or []): raise ValueError('CSV fora do formato oficial Lichess')
            for row in rows:
                id=row['PuzzleId']; fen=row['FEN']; moves=row['Moves']; rating=int(row['Rating']); tags=tags_for(fen,moves,row['Themes'])
                batch.append((id,fen,moves,rating,int(row.get('Popularity') or 0),tags,row.get('GameUrl',''),row.get('OpeningTags','')))
                tagbatch.extend((tag,rating,id) for tag in tags.split()); count+=1
                if len(batch)>=20000:
                    flush()
                    if report: setjob(rows=count,message=f'{count:,} exercícios importados')
            if batch: flush()
        if not count: raise ValueError('Banco vazio')
        if report: setjob(phase='indexing',rows=count,message='Construindo índices para filtros...')
        c.executescript('CREATE INDEX puzzle_rating ON puzzles(rating,id); CREATE INDEX tag_rating ON tags(tag,rating,id); CREATE TABLE theme_counts AS SELECT tag,count(*) AS count FROM tags GROUP BY tag;')
        c.executemany('INSERT INTO meta VALUES(?,?)',[('count',str(count)),('source',str(path.name)),('demo',str(int(path.name=='demo.csv'))),('imported_at',__import__('datetime').datetime.now().isoformat(timespec='seconds'))])
        c.commit()
        if report:
            setjob(phase='verify',rows=count,message='Verificando integridade do banco...')
            if c.execute('PRAGMA quick_check').fetchone()[0]!='ok': raise ValueError('Banco de exercícios inválido')
        return count
    finally: c.close()

def remote_snapshot():
    req=urllib.request.Request(URL,method='HEAD',headers={'User-Agent':'Caissa local puzzle trainer/1.0','Accept-Encoding':'identity'})
    with urllib.request.urlopen(req,timeout=30) as r:
        if not r.geturl().startswith('https://'): raise ValueError('Download inseguro')
        return {'etag':r.headers.get('ETag',''),'modified':r.headers.get('Last-Modified','')}

def snapshot_changed(meta,remote):
    if meta.get('demo')=='1': return True
    if meta.get('official_etag') and remote.get('etag'):
        return meta['official_etag']!=remote['etag']
    if remote.get('modified'):
        try:
            latest=parsedate_to_datetime(remote['modified']).astimezone(timezone.utc)
            previous=parsedate_to_datetime(meta['official_modified']).astimezone(timezone.utc) if meta.get('official_modified') else datetime.fromisoformat(meta['imported_at']).astimezone(timezone.utc)
            return latest>previous
        except (ValueError,TypeError,KeyError,OverflowError): pass
    return None

def puzzle_validator(snapshot):
    # Weak ETags are not valid byte validators for If-Range.
    etag=snapshot.get('etag','')
    return etag if re.fullmatch(r'"[^"\r\n]+"',etag) else snapshot.get('modified','')

def puzzle_snapshot():
    try:
        d=json.loads(ARCHIVE.with_suffix('.part.json').read_text(encoding='utf-8'))
        if isinstance(d,dict) and d.get('url')==URL and all(isinstance(d.get(k),str) for k in ('etag','modified')) and type(d.get('size')) is int:
            return d
    except (OSError,ValueError):pass
    return {}

def download_archive():
    import hashlib
    part=ARCHIVE.with_suffix('.part')
    meta=ARCHIVE.with_suffix('.part.json')
    old=puzzle_snapshot()
    limit=2*1024**3
    offset=part.stat().st_size if part.is_file() else 0
    headers={'User-Agent':'Caissa local puzzle trainer/1.0','Accept-Encoding':'identity'}
    validator=puzzle_validator(old)
    if validator and 0<offset<old['size']<=limit:
        headers.update({'Range':f'bytes={offset}-','If-Range':validator})
    else:offset=0
    try:
        response=urllib.request.urlopen(urllib.request.Request(URL,headers=headers),timeout=60)
    except urllib.error.HTTPError as exc:
        if not offset or exc.code!=416:raise
        offset=0
        headers.pop('Range');headers.pop('If-Range')
        response=urllib.request.urlopen(urllib.request.Request(URL,headers=headers),timeout=60)
    with response as r:
        if not r.geturl().startswith('https://'):raise ValueError('Download inseguro')
        snapshot={'url':URL,'etag':r.headers.get('ETag',''),'modified':r.headers.get('Last-Modified','')}
        code=getattr(r,'status',200)
        length=int(r.headers.get('Content-Length') or 0)
        if code==206:
            bounds=f"bytes {offset}-{old['size']-1}/{old['size']}" if offset else None
            if not offset or r.headers.get('Content-Range')!=bounds or puzzle_validator(snapshot)!=validator or (length and length+offset!=old['size']):
                raise ValueError('Faixa ou versão incompatível. Arquivo parcial preservado.')
            total=old['size']
        elif code==200:
            offset=0
            total=length
        else:raise ValueError('Resposta inesperada do servidor de exercícios')
        if not 0<=total<=limit:raise ValueError('Arquivo maior que o esperado')
        snapshot['size']=total
        got=offset
        if not offset:
            # Invalidate the old identity before truncating. Never relabel old bytes.
            meta.unlink(missing_ok=True)
            part.write_bytes(b'')
            library_write_json(meta,snapshot)
        setjob(bytes=got,total=total,message='Retomando exercícios…' if offset else 'Baixando exercícios…')
        with part.open('ab') as out:
            while chunk:=r.read(1024*1024):
                got+=len(chunk)
                if got>limit or (total and got>total):raise ValueError('Arquivo maior que o esperado')
                out.write(chunk);setjob(bytes=got,total=total)
        if not got or (total and got!=total):raise ValueError('Download incompleto. Tente novamente para continuar.')
    with part.open('rb') as data:snapshot.update(size=got,sha256=hashlib.file_digest(data,'sha256').hexdigest())
    library_write_json(meta,snapshot)
    os.replace(part,ARCHIVE)
    return snapshot

def cached_puzzles(reuse,remote):
    import hashlib
    saved=puzzle_snapshot()
    if not ARCHIVE.is_file() or ARCHIVE.stat().st_size!=saved.get('size') or not saved.get('sha256'):return {}
    if not reuse and (not puzzle_validator(saved) or puzzle_validator(saved)!=puzzle_validator(remote)):return {}
    with ARCHIVE.open('rb') as data:
        return saved if hashlib.file_digest(data,'sha256').hexdigest()==saved['sha256'] else {}

def import_job(path=None,reuse=False):
    official=path is None
    snapshot={}
    remote={}
    try:
        if official:
            if not reuse and DB.exists():
                with LOCK, closing(connect()) as c:
                    meta=dict(c.execute('SELECT key,value FROM meta').fetchall())
                if meta.get('demo')!='1':
                    setjob(phase='download',message='Verificando se existe uma nova base oficial...',rows=0,bytes=0,total=0)
                    remote=remote_snapshot()
                    changed=snapshot_changed(meta,remote)
                    if changed is not True:
                        setjob(phase='done',message='Base já atualizada. Nenhum download necessário.' if changed is False else 'Não foi possível confirmar uma versão mais recente. Base instalada preservada.',rows=int(meta['count']))
                        return
            if shutil.disk_usage(DATA).free<MIN_FREE: raise RuntimeError('Reserve pelo menos 15 GB livres na unidade do CAISSA e tente novamente.')
            snapshot=cached_puzzles(reuse or not remote,remote)
            if snapshot:
                setjob(phase='import',message='Reutilizando arquivo oficial já baixado...',rows=0)
            else:
                setjob(phase='download',message='Baixando arquivo oficial...',rows=0,bytes=0,total=0)
                snapshot=download_archive() or {}
            path=ARCHIVE
        setjob(phase='import',rows=0,message='Importando exercícios...')
        n=build(path,TEMP,True)
        if official and n<1000000: raise ValueError('Base oficial incompleta: quantidade inesperada de exercícios')
        if official and snapshot:
            with closing(connect(TEMP)) as c:
                c.executemany('INSERT OR REPLACE INTO meta VALUES(?,?)',[('official_etag',snapshot.get('etag','')),('official_modified',snapshot.get('modified',''))]);c.commit()
        with LOCK:
            os.replace(TEMP,DB)
            job.update(phase='done',rows=n,message='Banco pronto!')
        if official:
            try:
                ARCHIVE.unlink(missing_ok=True)
                ARCHIVE.with_suffix('.part.json').unlink(missing_ok=True)
            except OSError: pass
    except Exception as e:
        setjob(phase='error',message=str(e))
        TEMP.unlink(missing_ok=True)

def start_import(automatic=False):
    with LOCK:
        if job['phase'] in ACTIVE_PHASES: return False
        if automatic:
            with closing(connect()) as c:
                meta=dict(c.execute('SELECT key,value FROM meta').fetchall())
            if meta.get('demo')!='1': return False
        job.update(phase='download',message='Preparando importação automática...' if automatic else 'Preparando importação',rows=0,bytes=0,total=0)
    threading.Thread(target=import_job,kwargs={'reuse':automatic},daemon=True).start()
    return True

def query(params):
    lo=max(0,int(params.get('min',['0'])[0])); hi=min(4000,int(params.get('max',['3500'])[0])); n=min(200,max(1,int(params.get('n',['20'])[0])))
    if lo>hi: raise ValueError('Rating mínimo maior que máximo')
    themes=list(dict.fromkeys(params.get('theme',[])))[:30]; mode=params.get('mode',['any'])[0]
    pop=int(params.get('pop',['-100'])[0]); args=[lo,hi]; conditions=['p.rating BETWEEN ? AND ?'];
    if pop>-100: conditions.append('p.popularity>=?'); args.append(pop)
    # Indexed tag candidates; sample uniformly within the eligible set using SQLite random order.
    with LOCK, closing(connect()) as c:
        if themes:
            marks=','.join('?'*len(themes)); sql=f'SELECT id FROM tags WHERE tag IN ({marks}) AND rating BETWEEN ? AND ? GROUP BY id'
            a=themes+[lo,hi]
            if mode=='all': sql+=' HAVING count(*)=?'; a.append(len(themes))
            q='SELECT p.* FROM ('+sql+') t JOIN puzzles p ON p.id=t.id'
            if pop>-100: q+=' WHERE p.popularity>=?'; a.append(pop)
        else: q='SELECT p.* FROM puzzles p WHERE '+' AND '.join(conditions); a=args
        excluded=list(dict.fromkeys(params.get('exclude',[])))[:200]
        if excluded:
            q='SELECT p.* FROM ('+q+') p WHERE p.id NOT IN ('+','.join('?'*len(excluded))+')';a+=excluded
        order=params.get('order',['random'])[0]
        if order in ('stream','streamRating'):
            cursor=params.get('afterId',[''])[0]; ceiling=params.get('beforeId',[''])[0]
            if len(cursor)>64 or len(ceiling)>64: raise ValueError('Cursor inválido')
            bounds=[]
            if cursor:
                if order=='streamRating':
                    rating=int(params.get('afterRating',['0'])[0])
                    bounds.append('(p.rating,p.id)>(?,?)');a.extend([rating,cursor])
                else: bounds.append('p.id>?');a.append(cursor)
            if ceiling and order=='stream':bounds.append('p.id<=?');a.append(ceiling)
            if bounds:q='SELECT p.* FROM ('+q+') p WHERE '+' AND '.join(bounds)
            q+=' ORDER BY '+('p.rating,p.id' if order=='streamRating' else 'p.id')
        elif order=='asc': q+=' ORDER BY p.rating ASC, random()'
        else: q+=' ORDER BY random()'
        return [dict(r) for r in c.execute(q+' LIMIT ?',a+[n])]

def valid_profile_payload(raw):
    if not raw:return None
    try:
        d=json.loads(raw)
        if isinstance(d,dict) and type(d.get('rating')) in (int,float) and 0<=d['rating']<=4000 and isinstance(d.get('history'),list) and all(isinstance(x,dict) and isinstance(x.get('puzzle'),dict) and type(x.get('ok')) is bool for x in d['history']):return d
    except (ValueError,TypeError):pass
    return None

def profile_read():
    with PROFILE_LOCK, closing(sqlite3.connect(PROFILE,timeout=15)) as c:
        c.execute('CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,payload TEXT NOT NULL,previous TEXT)')
        row=c.execute('SELECT revision,payload FROM profile WHERE id=1').fetchone()
        if not row:return {'revision':0,'state':None}
        state=valid_profile_payload(row[1])
        if state is not None:return {'revision':row[0],'state':state}
        previous=c.execute('SELECT previous FROM profile WHERE id=1').fetchone()[0]
        state=valid_profile_payload(previous);source='revisão anterior'
        if state is None:
            for path in sorted((DATA/'backups').glob('profile-????-??-??.json'),reverse=True):
                try:state=valid_profile_payload(path.read_text(encoding='utf-8'))
                except OSError:continue
                if state is not None:source=path.name;break
        if state is None:raise ValueError('Perfil danificado sem cópia recuperável; preserve o banco original.')
        # Keep corrupted payload intact until the user explicitly saves a new revision.
        return {'revision':row[0],'state':state,'recovered':source}

def profile_write(body):
    if not isinstance(body,dict) or type(body.get('revision')) is not int or body['revision']<0: raise ValueError('Revisão inválida')
    state=body.get('state')
    if not isinstance(state,dict) or type(state.get('rating')) not in (int,float) or not 0<=state['rating']<=4000 or not isinstance(state.get('history'),list) or len(state['history'])>100000: raise ValueError('Perfil inválido')
    for key in ('skills','cards','favorites','rushErrors','preferences'):
        if key in state and not isinstance(state[key],dict):raise ValueError('Perfil inválido: '+key)
    for x in state['history']:
        if not isinstance(x,dict) or type(x.get('ok')) is not bool or not isinstance(x.get('puzzle'),dict):raise ValueError('Histórico inválido')
        p=x['puzzle']
        if not all(isinstance(p.get(k),str) for k in ('id','fen','moves','themes')) or type(p.get('rating')) not in (int,float):raise ValueError('Exercício inválido')
    payload=json.dumps(state,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if len(payload.encode('utf-8'))>updates.MAX-1024: raise ValueError('Perfil excede o limite local')
    with PROFILE_LOCK, closing(sqlite3.connect(PROFILE,timeout=15)) as c:
        c.execute('CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,payload TEXT NOT NULL,previous TEXT)')
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT revision,payload,previous FROM profile WHERE id=1').fetchone()
        revision=row[0] if row else 0
        if revision!=body['revision']: return {'conflict':True,'revision':revision}
        # Do not replace the last recoverable revision with a corrupt payload.
        previous=None
        if row:
            previous=next((raw for raw in row[1:] if valid_profile_payload(raw) is not None),None)
            if previous is None:
                for path in sorted((DATA/'backups').glob('profile-????-??-??.json'),reverse=True):
                    try:raw=path.read_text(encoding='utf-8')
                    except OSError:continue
                    if valid_profile_payload(raw) is not None:previous=raw;break
        c.execute('INSERT OR REPLACE INTO profile VALUES(1,?,?,?)',(revision+1,payload,previous))
        c.commit()
        backup=daily_profile_backup(previous if previous is not None else payload)
        return {'revision':revision+1,'saved':True,'backup':backup}

def storage_info():
    def size(path):
        try:return Path(path).stat().st_size if path else 0
        except OSError:return 0
    return {'puzzles':size(DB),'profile':size(PROFILE),'engine':size(engine.binary()),'free':shutil.disk_usage(DATA).free}

def status():
    with LOCK: j=dict(job)
    with LOCK, closing(connect()) as c:
        m=dict(c.execute('SELECT key,value FROM meta').fetchall()); tags=[dict(x) for x in c.execute('SELECT tag,count FROM theme_counts ORDER BY tag')]
    return {'job':j,'count':int(m['count']),'demo':m['demo']=='1','themes':tags,'source':m['source'],'imported_at':m.get('imported_at'),'version':updates.version(),'engine':bool(engine.binary()),'engine_install':dict(engine.INSTALL_STATE),'engine_info':engine.engine_info(),'storage':storage_info(),'data_path':str(DATA),'update_url':updates.config().get('url',''),'pending':updates.PENDING.exists(),'update_download':updates.download_status(),'auto_restart':AUTO_RESTART,'restart_requested':RESTART_REQUESTED.is_set()}

# Chess.com public archives, fetched only on demand. No authentication or live games.
CHESS_API='https://api.chess.com/pub/player/'
CHESS_LOCK=threading.Lock()
CHESS_CACHE={}
class ChessRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlparse(newurl)
        if u.scheme!='https' or u.netloc!='api.chess.com' or not u.path.startswith('/pub/player/'):
            raise ValueError('Redirecionamento fora da API oficial')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def chess_username(name):
    name=name.strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{3,50}',name): raise ValueError('Nome de usuário Chess.com inválido')
    return name

def chess_fetch(name,suffix):
    name=chess_username(name)
    if suffix!='archives' and not re.fullmatch(r'\d{4}/(?:0[1-9]|1[0-2])',suffix): raise ValueError('Mês inválido')
    key=(name,suffix)
    with CHESS_LOCK:
        cached=CHESS_CACHE.get(key)
        now=time.monotonic()
        if cached and now-cached[0]<300:return cached[1]
        url=CHESS_API+name+'/games/'+suffix
        opener=urllib.request.build_opener(ChessRedirect())
        headers={'User-Agent':f'CAISSA/{updates.version()} (username: {name}; independent local chess analysis)','Accept':'application/json'}
        try:
            with opener.open(urllib.request.Request(url,headers=headers),timeout=25) as r:
                raw=r.read(20*1024*1024+1)
            if len(raw)>20*1024*1024:raise ValueError('Arquivo mensal grande demais; use o PGN manual')
            d=json.loads(raw)
        except urllib.error.HTTPError as exc:
            if exc.code in (404,410):raise ValueError('Usuário ou arquivo não disponível no Chess.com') from None
            if exc.code==429:raise ValueError('Limite temporário do Chess.com. Tente mais tarde.') from None
            if exc.code==403:raise ValueError('A API do Chess.com recusou o acesso. Use o PGN manual ou tente mais tarde.') from None
            raise ValueError('Chess.com indisponível (HTTP '+str(exc.code)+')') from None
        if not isinstance(d,dict):raise ValueError('Resposta inválida do Chess.com')
        if len(CHESS_CACHE)>=8:CHESS_CACHE.pop(next(iter(CHESS_CACHE)))
        CHESS_CACHE[key]=(now,d)
        return d

def chess_archives(name):
    name=chess_username(name)
    d=chess_fetch(name,'archives')
    months=[]
    for u in d.get('archives',[]):
        if not isinstance(u,str):continue
        m=re.fullmatch(r'https://api\.chess\.com/pub/player/[^/]+/games/(\d{4}/(?:0[1-9]|1[0-2]))',u)
        if m:months.append(m[1])
    return {'username':name,'months':sorted(set(months),reverse=True)}

def chess_games(name,month):
    name=chess_username(name)
    d=chess_fetch(name,month)
    games=[]
    for g in d.get('games',[]):
        if not isinstance(g,dict) or g.get('rules')!='chess' or not g.get('end_time') or not isinstance(g.get('pgn'),str) or not g['pgn'] or len(g['pgn'])>150000:continue
        w,b=g.get('white',{}),g.get('black',{})
        if not isinstance(w,dict) or not isinstance(b,dict):continue
        if name not in (str(w.get('username','')).lower(),str(b.get('username','')).lower()):continue
        def player(p):return {'username':str(p.get('username',''))[:100],'rating':p.get('rating'),'result':str(p.get('result',''))[:40]}
        games.append({'white':player(w),'black':player(b),'time_class':str(g.get('time_class',''))[:30],'end_time':int(g['end_time']),'rated':bool(g.get('rated')),'pgn':g['pgn']})
    games.sort(key=lambda g:g['end_time'],reverse=True)
    return {'username':name,'month':month,'games':games}


# Persistent review cache and daily profile snapshots. Disk failures do not block analysis.
def daily_profile_backup(payload):
    try:
        directory=DATA/'backups';directory.mkdir(parents=True,exist_ok=True)
        dest=directory/('profile-'+datetime.now(timezone.utc).date().isoformat()+'.json')
        if not dest.exists():
            temp=dest.with_suffix('.tmp')
            with temp.open('w',encoding='utf-8') as f:
                f.write(payload);f.flush();os.fsync(f.fileno())
            os.replace(temp,dest)
        for old in sorted(directory.glob('profile-????-??-??.json'),reverse=True)[14:]:
            old.unlink(missing_ok=True)
        return True
    except OSError:return False

def profile_backups():
    directory=DATA/'backups'
    return {'directory':str(directory),'dates':[p.stem[8:] for p in sorted(directory.glob('profile-????-??-??.json'),reverse=True)]}

def profile_backup_read(date):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):raise ValueError('Data inválida')
    path=DATA/'backups'/('profile-'+date+'.json')
    if not path.is_file():raise ValueError('Backup não encontrado')
    return json.loads(path.read_text(encoding='utf-8'))

def cached_review_batch(fens,depth=14,multipv=3,threads=None,hash_mb=None,request_id=None):
    engine.check_cancel(request_id)
    if not isinstance(fens,list) or not 1<=len(fens)<=4:raise ValueError('Bloco de revisão deve ter 1 a 4 posições')
    for fen in fens:engine.validate_fen(fen)
    if type(multipv) is not int or multipv not in (1,3):raise ValueError('Variantes de revisão inválidas')
    if threads is not None and (type(threads) is not int or not 1<=threads<=min(16,os.cpu_count() or 1)):raise ValueError('Quantidade de threads indisponível')
    if hash_mb is not None and (type(hash_mb) is not int or hash_mb not in (128,256,512,1024)):raise ValueError('Memória Hash inválida')
    depth=max(8,min(22,int(depth)))
    path=engine.binary()
    if not path:return engine.analyze_batch(fens,depth,multipv,threads,hash_mb,**({'request_id':request_id} if request_id else {}))
    stat=Path(path).stat()
    identity=[str(Path(path).resolve()),stat.st_size,stat.st_mtime_ns,updates.version(),depth,multipv,threads,hash_mb,engine.TABLEBASE_PATH,engine.TABLEBASE_GENERATION,[(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in sorted((DATA/'syzygy').glob('*.rtb?'))]]
    keys=[json.dumps(identity+[fen],separators=(',',':')) for fen in fens]
    db=DATA/'review-cache.sqlite'
    hits={}
    try:
        with closing(sqlite3.connect(db,timeout=5)) as c:
            c.execute('CREATE TABLE IF NOT EXISTS evaluations(k TEXT PRIMARY KEY,payload TEXT NOT NULL,used INTEGER NOT NULL)')
            for key in set(keys):
                row=c.execute('SELECT payload FROM evaluations WHERE k=?',(key,)).fetchone()
                if row:
                    value=json.loads(row[0])
                    if value.get('lines') and all(x.get('depth',0)>=depth for x in value['lines']):
                        hits[key]=value
                        c.execute('UPDATE evaluations SET used=? WHERE k=?',(time.time_ns(),key))
            c.commit()
    except (sqlite3.Error,OSError,ValueError,TypeError):hits={}
    missing=list(dict.fromkeys(key for key in keys if key not in hits))
    if missing:
        values=engine.analyze_batch([fens[keys.index(k)] for k in missing],depth,multipv,threads,hash_mb,**({'request_id':request_id} if request_id else {}))
        hits.update(zip(missing,values))
        try:
            with closing(sqlite3.connect(db,timeout=5)) as c:
                c.execute('CREATE TABLE IF NOT EXISTS evaluations(k TEXT PRIMARY KEY,payload TEXT NOT NULL,used INTEGER NOT NULL)')
                for key,value in zip(missing,values):
                    if value.get('lines') and all(x.get('depth',0)>=depth for x in value['lines']):
                        c.execute('INSERT OR REPLACE INTO evaluations VALUES(?,?,?)',(key,json.dumps(value,separators=(',',':')),time.time_ns()))
                c.execute('DELETE FROM evaluations WHERE k IN (SELECT k FROM evaluations ORDER BY used DESC LIMIT -1 OFFSET 100000)')
                c.commit()
        except (sqlite3.Error,OSError,ValueError,TypeError):pass
    engine.check_cancel(request_id)
    return [hits[k] for k in keys]

# External queries are explicit and restricted to the official public services.
class StudyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urlparse(newurl).scheme!='https' or urlparse(newurl).hostname!=urlparse(req.full_url).hostname:
            raise ValueError('Redirecionamento externo bloqueado')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def study_online(base,fen,token=None):
    from urllib.parse import urlencode
    engine.validate_fen(fen)
    url=base+'?'+urlencode({'fen':fen})
    opener=urllib.request.build_opener(StudyRedirect())
    headers={'User-Agent':'CAISSA/'+updates.version(),'Accept':'application/json'}
    if token:
        if base!='https://explorer.lichess.ovh/masters' or not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{10,200}',token):raise ValueError('Token inválido')
        headers['Authorization']='Bearer '+token
    try:
        with opener.open(urllib.request.Request(url,headers=headers),timeout=15) as r:
            raw=r.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:raise ValueError('Resposta externa excede o limite')
        d=json.loads(raw)
    except urllib.error.HTTPError as e:
        if e.code in (401,403):raise ValueError('Acesso ao serviço negado. Verifique a autenticação e permissões do Lichess.') from None
        if e.code==429:raise ValueError('Limite de consultas do serviço atingido. Tente mais tarde.') from None
        raise ValueError('Serviço externo indisponível (HTTP '+str(e.code)+')') from None
    except urllib.error.URLError as e:raise ValueError('Serviço externo indisponível; verifique a conexão') from None
    if not isinstance(d,dict):raise ValueError('Resposta externa inválida')
    return d

def study_masters(fen,token=None):
    d=study_online('https://explorer.lichess.ovh/masters',fen,token) if token else study_online('https://explorer.lichess.ovh/masters',fen)
    rows=[]
    for m in d.get('moves',[])[:30]:
        if not isinstance(m,dict) or not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?',str(m.get('uci',''))):continue
        if not all(type(m.get(k)) is int and m[k]>=0 for k in ('white','draws','black')):continue
        rows.append({k:m[k] for k in ('uci','white','draws','black')})
    opening=d.get('opening') or {}
    return {'source':'Lichess Masters','opening':str(opening.get('name',''))[:150] if isinstance(opening,dict) else '', 'moves':rows}


# Syzygy manager: official mirror, SHA-256, atomic completed files and resume by file.
TB_BASE='https://tablebase.lichess.ovh/tables/standard/'
TB_LOCK=threading.Lock()
TB_STOP=threading.Event()
TB_STATE={'phase':'idle','message':'Tabelas locais opcionais','files':0,'total':0,'bytes':0}
CHESS_ARCHIVE='https://files.pythonhosted.org/packages/93/09/7d04d7581ae3bb8b598017941781bceb7959dd1b13e3ebf7b6a2cd843bc9/chess-1.11.2.tar.gz'
CHESS_SHA='a8b43e5678fdb3000695bdaa573117ad683761e5ca38e591c4826eba6d25bb39'
def tb_update(**kw):
    with TB_LOCK:TB_STATE.update(kw)

def tb_status():
    with TB_LOCK:result=dict(TB_STATE)
    directory=DATA/'syzygy'
    files=[p for p in directory.glob('*.rtb?') if p.is_file() and p.suffix in ('.rtbw','.rtbz')]
    result.update(directory=str(directory),installed_files=len(files),installed_bytes=sum(p.stat().st_size for p in files),free=shutil.disk_usage(DATA).free)
    try:
        marker=json.loads((directory/'verified.json').read_text(encoding='utf-8'))
        entries=marker.get('files',[])
        result['complete_pieces']=marker.get('pieces',0) if entries and all((directory/x).is_file() for x in entries) else 0
    except (OSError,ValueError,TypeError):result['complete_pieces']=0
    result['reader_ready']=(DATA/'syzygy-reader'/'chess'/'__init__.py').is_file()
    return result

def tb_request(url):
    if not (url.startswith(TB_BASE) or url==CHESS_ARCHIVE):raise ValueError('Origem Syzygy não autorizada')
    opener=urllib.request.build_opener(StudyRedirect())
    return opener.open(urllib.request.Request(url,headers={'User-Agent':'CAISSA/'+updates.version()}),timeout=35)

def tb_manifest(raw,pieces):
    if pieces not in (3,4,5):raise ValueError('Escolha 3, 4 ou 5 peças')
    entries={}
    for line in raw.splitlines():
        m=re.fullmatch(r'([a-fA-F0-9]{64})\s+\*?(?:\./)?(?:3-4-5-(?:wdl|dtz)/)?(K[QRBNP]{0,3}vK[QRBNP]{0,3}\.rtb[ wz])',line.strip())
        if not m:continue
        digest,name=m.groups()
        if len(name.split('.')[0].replace('v',''))>pieces:continue
        entries[name]=digest.lower()
    expected={3:10,4:70,5:290}[pieces]
    if len(entries)!=expected:raise ValueError('Manifesto incompleto: '+str(len(entries))+'/'+str(expected))
    return entries

def tb_hash(path):
    import hashlib
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def tb_download(url,dest,digest,limit):
    import hashlib
    if dest.is_file() and tb_hash(dest)==digest:return False
    temp=dest.with_name(dest.name+'.part')
    h=hashlib.sha256();size=0
    try:
        with tb_request(url) as r,temp.open('wb') as out:
            length=r.headers.get('Content-Length') if getattr(r,'headers',None) else None
            try:total=int(length or 0)
            except (ValueError,TypeError):total=0
            tb_update(file_bytes=0,file_total=total if 0<total<=limit else 0)
            for b in iter(lambda:r.read(256*1024),b''):
                if TB_STOP.is_set():raise InterruptedError('Instalação pausada')
                size+=len(b)
                if size>limit:raise ValueError('Arquivo excede limite')
                h.update(b);out.write(b)
                tb_update(file_bytes=size)
                if size//(1024*1024)!=(size-len(b))//(1024*1024):
                    with TB_LOCK:TB_STATE['message']='Baixando '+dest.name+' · '+str(size//1048576)+' MiB'
            out.flush();os.fsync(out.fileno())
        if h.hexdigest()!=digest:raise ValueError('SHA-256 incorreto: '+dest.name)
        os.replace(temp,dest);return True
    finally:temp.unlink(missing_ok=True)

def tb_reader_install():
    # Pure Python reader from the pinned official sdist; no setup scripts or pip execution.
    import tarfile,tempfile
    folder=DATA/'syzygy-reader';package=folder/'chess'
    if (package/'__init__.py').is_file() and (package/'syzygy.py').is_file():return
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='reader-',dir=folder) as tmp:
        tmp=Path(tmp);archive=tmp/'chess.tar.gz'
        tb_download(CHESS_ARCHIVE,archive,CHESS_SHA,8*1024*1024)
        out=tmp/'chess';out.mkdir()
        with tarfile.open(archive,'r:gz') as tar:
            for m in tar:
                name=m.name
                if m.isfile() and re.fullmatch(r'chess-1\.11\.2/chess/[A-Za-z_][A-Za-z0-9_]*\.py',name) and m.size<=2*1024*1024:
                    (out/Path(name).name).write_bytes(tar.extractfile(m).read())
                elif m.isfile() and name in ('chess-1.11.2/LICENSE.txt','chess-1.11.2/COPYING','chess-1.11.2/LICENSE'):
                    (folder/Path(name).name).write_bytes(tar.extractfile(m).read())
        if not (out/'__init__.py').is_file() or not (out/'syzygy.py').is_file():raise ValueError('Leitor Syzygy incompleto')
        # Keep source archive for attribution and GPL license, do not change system Python.
        shutil.copy2(archive,folder/'chess-1.11.2.tar.gz')
        if package.exists():shutil.rmtree(package)
        os.replace(out,package)

def tb_install(pieces):
    directory=DATA/'syzygy';directory.mkdir(parents=True,exist_ok=True)
    # Full set is ~939 MiB; leave headroom for the database and atomic downloads.
    if shutil.disk_usage(DATA).free<(1200 if pieces==5 else 100 if pieces==4 else 20)*1024*1024:
        raise ValueError('Espaço livre insuficiente para instalar o conjunto selecionado')
    tb_update(phase='manifest',message='Consultando SHA-256 do espelho Lichess',files=0,total=0,bytes=0)
    with tb_request(TB_BASE+'sha256') as r:
        raw=r.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise ValueError('Manifesto excede limite')
    entries=tb_manifest(raw.decode('ascii'),pieces)
    tb_update(phase='download',total=len(entries),files=0,file_bytes=0,file_total=0)
    for i,(name,digest) in enumerate(sorted(entries.items(),key=lambda x:(len(x[0]),x[0]))):
        if TB_STOP.is_set():raise InterruptedError('Instalação pausada')
        folder='3-4-5-wdl/' if name.endswith('.rtbw') else '3-4-5-dtz/'
        dest=directory/name
        tb_update(message='Verificando '+name+' · '+str(i+1)+'/'+str(len(entries)),file_bytes=0,file_total=0)
        tb_download(TB_BASE+folder+name,dest,digest,1024*1024*1024)
        with TB_LOCK:TB_STATE['files']=i+1;TB_STATE['bytes']+=dest.stat().st_size
    tb_update(phase='reader',message='Instalando leitor offline verificado')
    tb_reader_install()
    # A larger already verified set must not be downgraded by a smaller installation.
    old=tb_status()['complete_pieces']
    if pieces>=old:
        temp=directory/'verified.tmp'
        temp.write_text(json.dumps({'pieces':pieces,'files':list(entries)}),encoding='utf-8')
        os.replace(temp,directory/'verified.json')
    engine.configure_tablebases(directory)
    tb_update(phase='done',message='Syzygy local verificado; Stockfish usará as tabelas na próxima busca.')
    return tb_status()

def tb_start(pieces):
    if type(pieces) is not int or pieces not in (3,4,5):raise ValueError('Conjunto inválido')
    with TB_LOCK:
        if TB_STATE['phase'] in ('manifest','download','reader','starting'):return dict(TB_STATE)
        TB_STOP.clear();TB_STATE.update(phase='starting',message='Preparando instalação',files=0,total=0,bytes=0)
        def run():
            try:tb_install(pieces)
            except InterruptedError:tb_update(phase='paused',message='Pausado. Arquivos concluídos serão reaproveitados.')
            except Exception as exc:tb_update(phase='error',message=str(exc))
        threading.Thread(target=run,name='CAISSA-Syzygy-installer',daemon=True).start()
        return dict(TB_STATE)

def tb_cancel():
    TB_STOP.set()
    return {'accepted':True}


def study_tablebase(fen,online=False):
    engine.validate_fen(fen)
    parts=fen.split()
    if parts[2]!='-' or sum(x.isalpha() for x in parts[0])>7:
        raise ValueError('Syzygy exige até sete peças e nenhum direito de roque')
    if online:
        d=study_online('https://tablebase.lichess.ovh/standard',fen)
        return {'source':'Lichess Syzygy online','category':str(d.get('category','unknown')),'dtz':d.get('dtz'),'moves':[{'uci':m.get('uci'),'category':m.get('category'),'dtz':m.get('dtz')} for m in d.get('moves',[])[:218] if isinstance(m,dict) and re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?',str(m.get('uci','')))]}
    directory=DATA/'syzygy'
    if not directory.is_dir():raise ValueError('Para consulta offline, coloque as tabelas Syzygy em '+str(directory))
    try:
        reader=DATA/'syzygy-reader'
        if reader.is_dir() and str(reader) not in sys.path:sys.path.insert(0,str(reader))
        import chess
        import chess.syzygy
    except ImportError:raise ValueError('Instale o conjunto Syzygy pelo gerenciador ou instale python-chess manualmente') from None
    board=chess.Board(fen)
    if not board.is_valid():raise ValueError('Posição ilegal')
    categories={-2:'loss',-1:'blessed-loss',0:'draw',1:'cursed-win',2:'win'}
    try:
        with chess.syzygy.open_tablebase(str(directory)) as tb:
            def probe(b):
                if b.is_checkmate():return 'loss',0
                if b.is_stalemate() or b.is_insufficient_material():return 'draw',0
                try:wdl=categories[tb.probe_wdl(b)]
                except KeyError:return 'unknown',None
                try:dtz=tb.probe_dtz(b)
                except KeyError:dtz=None
                return wdl,dtz
            category,dtz=probe(board);rows=[]
            if category=='unknown':raise ValueError('Tabela necessária não instalada para essa posição')
            for move in list(board.legal_moves):
                board.push(move)
                try:c,d=probe(board);rows.append({'uci':move.uci(),'category':c,'dtz':d})
                finally:board.pop()
            return {'source':'Syzygy local','category':category,'dtz':dtz,'moves':rows}
    except OSError as e:raise ValueError('Não foi possível ler as tabelas Syzygy locais: '+str(e)) from None



# Large personal PGN library, separate from the learning profile.
LIBRARY_INIT_LOCK=threading.Lock()
LIBRARY_INITIALIZED=set()

GAME_LIBRARY_OVERRIDE=None

def game_library_path():
    return GAME_LIBRARY_OVERRIDE if GAME_LIBRARY_OVERRIDE is not None else DATA/'games.sqlite'

def validate_library_location(c,config):
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('games','library_identity')")}
    if 'games' not in tables:raise ValueError('Arquivo externo sem biblioteca de partidas. Reconecte o disco original.')
    if config.get('identity') and ('library_identity' not in tables or not c.execute(
            'SELECT 1 FROM library_identity WHERE id=1 AND value=?',(config['identity'],)).fetchone()):
        raise ValueError('A biblioteca externa foi trocada. Reconecte o disco original.')

def load_library_location():
    global GAME_LIBRARY_OVERRIDE
    pointer=DATA/'library-location.json'
    if not pointer.exists():GAME_LIBRARY_OVERRIDE=None;return
    d=json.loads(pointer.read_text(encoding='utf-8'))
    path=Path(d['path'])
    if not path.is_absolute() or not path.is_file() or path.name!='games.sqlite':
        raise ValueError('Biblioteca externa indisponível. Reconecte o disco original; nenhum banco vazio será criado.')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c:validate_library_location(c,d)
    GAME_LIBRARY_OVERRIDE=path

def game_library_conn():
    path=game_library_path()
    c=sqlite3.connect(path.as_uri()+'?mode=rw',timeout=30,uri=True) if GAME_LIBRARY_OVERRIDE is not None else sqlite3.connect(path,timeout=30)
    if GAME_LIBRARY_OVERRIDE is not None:
        try:
            pointer=DATA/'library-location.json'
            if pointer.exists():validate_library_location(c,json.loads(pointer.read_text(encoding='utf-8')))
        except Exception:
            c.close()
            raise
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA busy_timeout=30000')
    # WAL allows study reads while imports commit small batches. Initialize once per database.
    with LIBRARY_INIT_LOCK:
        if path not in LIBRARY_INITIALIZED:
            c.execute('PRAGMA journal_mode=WAL')
            LIBRARY_INITIALIZED.add(path)
    c.execute('PRAGMA synchronous=NORMAL')
    c.execute('CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, folder TEXT NOT NULL, white TEXT NOT NULL, black TEXT NOT NULL, event TEXT NOT NULL, date TEXT NOT NULL, result TEXT NOT NULL, pgn TEXT NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS games_folder ON games(folder,id)')
    c.execute('CREATE TABLE IF NOT EXISTS review_notes(doc TEXT NOT NULL,slot TEXT NOT NULL,title TEXT NOT NULL,label TEXT NOT NULL,body TEXT NOT NULL,revision INTEGER NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(doc,slot)) WITHOUT ROWID')
    c.execute('CREATE TABLE IF NOT EXISTS game_shared_moves(key TEXT PRIMARY KEY, body TEXT NOT NULL) WITHOUT ROWID')
    c.execute('CREATE TABLE IF NOT EXISTS game_shared_pgn(game_id INTEGER PRIMARY KEY, key TEXT NOT NULL, header TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS game_shared_cursor(id INTEGER PRIMARY KEY CHECK(id=1), through_id INTEGER NOT NULL)')
    def full_pgn(gid,raw):
        if raw not in ('','CAISSA_SHARED_PGN_V1'):return raw
        row=c.execute('SELECT r.header,b.body FROM game_shared_pgn r JOIN game_shared_moves b ON b.key=r.key WHERE r.game_id=?',(gid,)).fetchone()
        if row is None:
            if raw=='':return raw
            raise ValueError('PGN compartilhado ausente; verifique a integridade da biblioteca')
        return row[0]+row[1]
    c.create_function('full_pgn',2,full_pgn)
    return c

def library_insert(body):
    import hashlib
    if not isinstance(body,dict) or not isinstance(body.get('games'),list) or not 1<=len(body['games'])<=100:raise ValueError('Lote de 1 a 100 partidas')
    folder=body.get('folder','Geral')
    if not isinstance(folder,str) or not folder.strip() or len(folder)>80:raise ValueError('Pasta inválida')
    if folder in CAT_FOLDERS:
        raise ValueError('Pasta reservada ao acervo de torneios. Escolha outra pasta para suas partidas pessoais.')
    rows=[]
    for g in body['games']:
        if not isinstance(g,dict):raise ValueError('Partida inválida')
        pgn=g.get('pgn')
        if not isinstance(pgn,str) or pgn=='CAISSA_SHARED_PGN_V1' or not 1<=len(pgn)<=150000:raise ValueError('PGN inválido')
        meta=[g.get(k,'') for k in ('white','black','event','date','result')]
        if not all(isinstance(x,str) and len(x)<=200 for x in meta):raise ValueError('Metadados inválidos')
        digest=hashlib.sha256((folder+'\0'+pgn).encode()).hexdigest()
        rows.append((digest,folder,*meta,pgn))
    with closing(game_library_conn()) as c:
        with c:
            added=c.executemany('INSERT OR IGNORE INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',rows).rowcount
        return {'added':added,'total':library_count(c)}

def library_search_name(name):
    import unicodedata
    return catalogue_name(''.join(ch for ch in unicodedata.normalize('NFKD',name) if not unicodedata.combining(ch)))

def fide_registry_import(path,month):
    """Import trusted local official FIDE XML; do not mix registry with PGN metadata."""
    import xml.etree.ElementTree as ET
    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',month or ''):raise ValueError('Informe o mês da lista AAAA-MM')
    if path.stat().st_size>2*1024**3:raise ValueError('XML excede 2 GiB')
    def rating(h,*keys):
        for k in keys:
            v=catalogue_rating(h.get(k))
            if v:return v
        return None
    with closing(sqlite3.connect(DATA/'fide-registry.sqlite',timeout=30)) as c:
        with c:
            c.execute('CREATE TABLE IF NOT EXISTS fide_registry(id TEXT NOT NULL,month TEXT NOT NULL,name TEXT NOT NULL,federation TEXT,title TEXT,standard INTEGER,rapid INTEGER,blitz INTEGER,PRIMARY KEY(id,month)) WITHOUT ROWID')
            c.execute('DELETE FROM fide_registry WHERE month=?',(month,))
            count=0
            iterator=ET.iterparse(path,events=('start','end'))
            _,root=next(iterator)
            for event,node in iterator:
                if event!='end' or node.tag!='player':continue
                h={x.tag:(x.text or '').strip() for x in node}
                pid=library_fide_id(h.get('fideid'));name=h.get('name','')[:200]
                if pid and name:
                    c.execute('INSERT OR REPLACE INTO fide_registry VALUES(?,?,?,?,?,?,?,?)',(pid,month,name,(h.get('country') or h.get('federation') or '')[:8],(h.get('title') or h.get('w_title') or '')[:16],rating(h,'rating','standard_rating'),rating(h,'rapid_rating'),rating(h,'blitz_rating')))
                    count+=1
                    if count>3000000:raise ValueError('Lista excede três milhões de registros')
                node.clear()
                root.clear()
            if not count:raise ValueError('Nenhum jogador FIDE reconhecido; confira o XML oficial')
    return count

def fide_registry_profile(pid):
    if not library_fide_id(pid):raise ValueError('ID FIDE inválido')
    path=DATA/'fide-registry.sqlite'
    if not path.exists():return {'rows':[],'source':'Lista FIDE local não importada'}
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as c:
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute('SELECT * FROM fide_registry WHERE id=? ORDER BY month DESC LIMIT 120',(pid,))]
    return {'rows':rows,'source':'Listas mensais FIDE importadas localmente'}

def library_fide_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_fide(game_id INTEGER PRIMARY KEY, white_id TEXT NOT NULL, black_id TEXT NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS fide_white ON catalogue_fide(white_id,game_id)')
    c.execute('CREATE INDEX IF NOT EXISTS fide_black ON catalogue_fide(black_id,game_id)')
    c.execute('CREATE TRIGGER IF NOT EXISTS fide_game_delete AFTER DELETE ON games BEGIN DELETE FROM catalogue_fide WHERE game_id=OLD.id; END')

def library_fide_id(value):
    return value if isinstance(value,str) and re.fullmatch(r'[1-9][0-9]{2,11}',value) else ''

def library_fide_batch(parser,limit=200):
    with closing(game_library_conn()) as c:
        library_fide_schema(c)
        rows=c.execute('SELECT g.id,full_pgn(g.id,g.pgn) pgn FROM games g NOT INDEXED WHERE g.folder IN '+CAT_SQL+' AND g.id>COALESCE((SELECT MAX(game_id) FROM catalogue_fide),0) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
        if not rows:rows=c.execute('SELECT g.id,full_pgn(g.id,g.pgn) pgn FROM games g WHERE g.folder IN '+CAT_SQL+' AND NOT EXISTS(SELECT 1 FROM catalogue_fide f WHERE f.game_id=g.id) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
    batch=[]
    for row in rows:
        h=parser.read_headers(io.StringIO(row['pgn'])) or {}
        batch.append((row['id'],library_fide_id(h.get('WhiteFideId') or h.get('WhiteFIDEId')),library_fide_id(h.get('BlackFideId') or h.get('BlackFIDEId'))))
    if batch:
        with closing(game_library_conn()) as c:
            with c:
                library_fide_schema(c)
                c.executemany('INSERT OR IGNORE INTO catalogue_fide VALUES(?,?,?)',batch)
    return len(batch)

def catalogue_only(q):
    # The Academy and the competition view share a database, not a search scope.
    enabled=q.get('catalogue',['0'])[0]=='1'
    if enabled and q.get('folder',[''])[0] not in ('',*CAT_FOLDERS):
        raise ValueError('Fonte fora do acervo de torneios')
    return enabled

def library_fide_players(q):
    term=q.get('q',[''])[0][:200]
    terms=library_search_name(term).split()[:8]
    if not terms:return {'rows':[],'scope':'IDs declarados nos PGNs locais'}
    folder=q.get('folder',[''])[0][:80]
    with closing(game_library_conn()) as c:
        library_fide_schema(c)
        c.create_function('player_name',1,library_search_name,deterministic=True)
        scoped=catalogue_only(q)
        source=' AND g.folder=?' if folder else (' AND g.folder IN '+CAT_SQL if scoped else '')
        args=[folder] if folder else []
        match='id=?' if library_fide_id(term) else ' AND '.join('instr(player_name(name),?)>0' for _ in terms)
        sql="""WITH players AS (
          SELECT f.white_id id,g.white name,g.date FROM catalogue_fide f JOIN games g ON g.id=f.game_id WHERE f.white_id<>''"""+source+"""
          UNION ALL SELECT f.black_id id,g.black name,g.date FROM catalogue_fide f JOIN games g ON g.id=f.game_id WHERE f.black_id<>''"""+source+"""
        ), candidates AS (SELECT DISTINCT id FROM players WHERE """+match+""")
        SELECT p.id,MIN(p.name) name,COUNT(*) games,MIN(p.date) first,MAX(p.date) last
        FROM players p JOIN candidates c ON c.id=p.id GROUP BY p.id ORDER BY games DESC,p.id LIMIT 40"""
        rows=[dict(r) for r in c.execute(sql,args+args+([term] if library_fide_id(term) else terms))]
    return {'rows':rows,'scope':'IDs declarados nos PGNs locais; não validados no cadastro FIDE.'}

def discovery_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS discovery_state(id INTEGER PRIMARY KEY CHECK(id=1),generation INTEGER NOT NULL,through_id INTEGER NOT NULL)')
    c.execute('INSERT OR IGNORE INTO discovery_state VALUES(1,1,0)')
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_names(
        generation INTEGER NOT NULL,folder TEXT NOT NULL,name TEXT NOT NULL,normalized TEXT NOT NULL,
        games INTEGER NOT NULL,first TEXT NOT NULL,last TEXT NOT NULL,PRIMARY KEY(generation,folder,name)) WITHOUT ROWID""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_events(
        generation INTEGER NOT NULL,folder TEXT NOT NULL,event TEXT NOT NULL,year TEXT NOT NULL,games INTEGER NOT NULL,
        PRIMARY KEY(generation,folder,event,year)) WITHOUT ROWID""")
    # Changing only PGN storage must not reset the player/event discovery index.
    legacy=c.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='discovery_dirty_update'").fetchone()
    if legacy and 'UPDATE OF' not in legacy[0].upper():
        c.execute('DROP TRIGGER discovery_dirty_update')
    for action,clause in (('update','UPDATE OF id,folder,white,black,event,date'),('delete','DELETE')):
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS discovery_dirty_{action} AFTER {clause} ON games
            WHEN OLD.id<=(SELECT through_id FROM discovery_state WHERE id=1)
            BEGIN UPDATE discovery_state SET generation=generation+1,through_id=0 WHERE id=1; END""")
    c.execute("""CREATE TRIGGER IF NOT EXISTS discovery_dirty_insert AFTER INSERT ON games
        WHEN NEW.id<=(SELECT through_id FROM discovery_state WHERE id=1)
        BEGIN UPDATE discovery_state SET generation=generation+1,through_id=0 WHERE id=1; END""")

def discovery_status(c):
    row=c.execute('SELECT generation,through_id FROM discovery_state WHERE id=1').fetchone()
    highest=c.execute('SELECT COALESCE(MAX(id),0) FROM games').fetchone()[0]
    return {'generation':row[0],'through_id':row[1],'highest_id':highest,'complete':row[1]>=highest}

def discovery_batch(limit=50000):
    with closing(game_library_conn()) as c:
        discovery_schema(c);c.commit()
        c.execute('BEGIN IMMEDIATE')
        with c:
            s=discovery_status(c);cursor=s['through_id'];generation=s['generation']
            end=c.execute('SELECT MAX(id) FROM (SELECT id FROM games WHERE id>? ORDER BY id LIMIT ?)',(cursor,limit)).fetchone()[0]
            if end is None:return 0
            for column in ('white','black'):
                rows=c.execute(f"""SELECT folder,{column} name,COUNT(*) n,MIN(date) first,MAX(date) last
                    FROM games WHERE id>? AND id<=? AND {column} NOT IN ('','?','-') GROUP BY folder,{column}""",(cursor,end))
                c.executemany("""INSERT INTO discovery_names VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(generation,folder,name) DO UPDATE SET games=games+excluded.games,
                    first=MIN(first,excluded.first),last=MAX(last,excluded.last)""",
                    ((generation,r['folder'],r['name'],library_search_name(r['name']),r['n'],r['first'],r['last']) for r in rows))
            c.execute("""INSERT INTO discovery_events
                SELECT ?,folder,event,substr(date,1,4),COUNT(*) FROM games WHERE id>? AND id<=? AND event NOT IN ('','?')
                GROUP BY folder,event,substr(date,1,4)
                ON CONFLICT(generation,folder,event,year) DO UPDATE SET games=games+excluded.games""",(generation,cursor,end))
            c.execute('UPDATE discovery_state SET through_id=? WHERE id=1',(end,))
            return end-cursor

def discovery_ready():
    with closing(game_library_conn()) as c:
        discovery_schema(c);c.commit();s=discovery_status(c)
    # Small fresh imports stay immediately searchable without a full database scan.
    if not s['complete'] and s['highest_id']-s['through_id']<=5000:discovery_batch(5000)
    return s

def discovery_loop():
    while True:
        try:
            library_require_space(minimum=1024**3)
            n=discovery_batch()
            time.sleep(.05 if n else 5)
        except Exception:
            time.sleep(30)

def library_name_key(name):
    # Suggest spelling/order variants, never infer identity from spelling alone.
    return ' '.join(sorted(library_search_name(name).split()))

def library_players(q):
    terms=library_search_name(q.get('q',[''])[0][:200]).split()[:8]
    folder=q.get('folder',[''])[0][:80]
    if not terms:return {'rows':[],'more':False,'complete':True}
    discovery_ready()
    with closing(game_library_conn()) as c:
        s=discovery_status(c)
        where=['generation=?'];args=[s['generation']]
        if catalogue_only(q) and not folder:where.append('folder IN '+CAT_SQL)
        if folder:where.append('folder=?');args.append(folder)
        for term in terms:where.append('instr(normalized,?)>0');args.append(term)
        rows=[dict(r) for r in c.execute("""SELECT name,SUM(games) games,MIN(first) first,MAX(last) last FROM discovery_names WHERE """
            +' AND '.join(where)+' GROUP BY name ORDER BY games DESC,name LIMIT 41',args)]
    for row in rows:row['name_key']=library_name_key(row['name'])
    return {'rows':rows[:40],'more':len(rows)>40,'complete':s['complete'],'through_id':s['through_id'],'highest_id':s['highest_id']}

def library_pace_schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS catalogue_pace(game_id INTEGER PRIMARY KEY,pace TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS cat_pace ON catalogue_pace(pace,game_id)")
    c.execute("CREATE TRIGGER IF NOT EXISTS pace_game_delete AFTER DELETE ON games BEGIN DELETE FROM catalogue_pace WHERE game_id=OLD.id; END")

def library_pace(headers):
    # Only explicit, simple PGN TimeControl metadata. Estimated 60-move total.
    tc=headers.get('TimeControl','')
    if not isinstance(tc,str) or not re.fullmatch(r'\d{1,7}(?:\+\d{1,5})?',tc):return 'unknown'
    base,_,inc=tc.partition('+')
    seconds=int(base)+60*int(inc or 0)
    if seconds<=0:return 'unknown'
    if seconds<180:return 'bullet'
    if seconds<=600:return 'blitz'
    if seconds<3600:return 'rapid'
    return 'classical'

def library_pace_batch(parser,limit=200):
    with closing(game_library_conn()) as c:
        library_pace_schema(c)
        rows=c.execute('SELECT g.id,full_pgn(g.id,g.pgn) pgn FROM games g WHERE g.id>COALESCE((SELECT MAX(game_id) FROM catalogue_pace),0) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
        if not rows:rows=c.execute('SELECT g.id,full_pgn(g.id,g.pgn) pgn FROM games g WHERE NOT EXISTS(SELECT 1 FROM catalogue_pace p WHERE p.game_id=g.id) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
    batch=[(r['id'],library_pace(parser.read_headers(io.StringIO(r['pgn'])) or {})) for r in rows]
    if batch:
        with closing(game_library_conn()) as c:
            with c:
                library_pace_schema(c)
                c.executemany('INSERT OR IGNORE INTO catalogue_pace VALUES(?,?)',batch)
    return len(batch)

def library_round(pgn):
    match=re.search(r'(?m)^\[Round\s+"([^"\r\n]{1,100})"\s*\]',pgn)
    return match.group(1) if match else '?'

def library_add_rounds(c,rows):
    if rows:
        ids=[r['id'] for r in rows]
        values={r['id']:library_round(r['pgn']) for r in c.execute('SELECT id,full_pgn(id,pgn) pgn FROM games WHERE id IN ('+','.join('?' for _ in ids)+')',ids)}
        for r in rows:r['round']=values.get(r['id'],'?')
    return rows

def library_events(q):
    term=q.get('q',[''])[0].strip()[:200]
    year=q.get('year',[''])[0]
    folder=q.get('folder',[''])[0][:80]
    if year and (not re.fullmatch(r'\d{4}',year) or year=='0000'):raise ValueError('Ano inválido')
    if len(term)<2 and not year:return {'rows':[],'complete':True}
    discovery_ready()
    with closing(game_library_conn()) as c:
        s=discovery_status(c);where=['generation=?'];args=[s['generation']]
        for word in term.split()[:12]:
            where.append('instr(lower(event),lower(?))>0');args.append(word)
        if year:where.append('year=?');args.append(year)
        if catalogue_only(q) and not folder:where.append('folder IN '+CAT_SQL)
        if folder:where.append('folder=?');args.append(folder)
        rows=[dict(r) for r in c.execute("SELECT event,year,SUM(games) games FROM discovery_events WHERE "+' AND '.join(where)+" GROUP BY event,year ORDER BY games DESC,event COLLATE NOCASE,year DESC LIMIT 50",args)]
    return {'rows':rows,'complete':s['complete'],'through_id':s['through_id'],'highest_id':s['highest_id']}

def library_event_filters(q,where,args):
    event=q.get('event',[''])[0].strip()[:200]
    if event:where.append('g.event=?');args.append(event)
    event_text=q.get('event_text',[''])[0].strip()[:200]
    for term in event_text.split()[:12]:
        where.append('instr(lower(g.event),lower(?))>0');args.append(term)
    year=q.get('year',[''])[0]
    if year:
        if not re.fullmatch(r'\d{4}',year) or year=='0000':raise ValueError('Ano inválido')
        where.append('g.date>=? AND g.date<?');args.extend([year+'.',year+'.~'])
    month=q.get('month',[''])[0]
    if month:
        if not re.fullmatch(r'\d{4}-(?:0[1-9]|1[0-2])',month) or month.startswith('0000'):raise ValueError('Mês inválido')
        prefix=month.replace('-','.')
        where.append('g.date>=? AND g.date<?');args.extend([prefix+'.',prefix+'.~'])
    round_name=q.get('round',[''])[0].strip()[:100]
    if round_name:where.append('pgn_round(full_pgn(g.id,g.pgn))=?');args.append(round_name)


LIBRARY_COMPLETE_DATE="g.date GLOB '[0-9][0-9][0-9][0-9].[0-9][0-9].[0-9][0-9]'"

VALID_YEAR_GLOB="'[1-9][0-9][0-9][0-9]*'"

def library_source_index(c):
    # One backfill in the index worker. Counters and games commit or roll back together.
    if has_source_index(c):return
    catalogue_schema(c)
    with c:
        if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
        if has_source_index(c):return
        c.execute('CREATE TABLE library_sources(folder TEXT PRIMARY KEY, games INTEGER NOT NULL, undated INTEGER NOT NULL) WITHOUT ROWID')
        c.execute('INSERT INTO library_sources SELECT folder,count(*),sum(date NOT GLOB '+VALID_YEAR_GLOB+') FROM games GROUP BY folder')
        add="""INSERT INTO library_sources VALUES(new.folder,1,new.date NOT GLOB """+VALID_YEAR_GLOB+""")
            ON CONFLICT(folder) DO UPDATE SET games=games+1,undated=undated+excluded.undated;"""
        remove="""UPDATE library_sources SET games=games-1,undated=undated-(old.date NOT GLOB """+VALID_YEAR_GLOB+""")
            WHERE folder=old.folder;
            DELETE FROM library_sources WHERE folder=old.folder AND games=0;"""
        for event,body in [('INSERT',add),('DELETE',remove),('UPDATE OF folder,date',remove+add)]:
            c.execute('CREATE TRIGGER source_'+event.split()[0]+' AFTER '+event+' ON games BEGIN '+body+' END')
        # These are candidates only. The query verifies current dates and source scope.
        c.execute('CREATE TABLE repeated_signatures(signature TEXT PRIMARY KEY) WITHOUT ROWID')
        c.execute("""INSERT INTO repeated_signatures SELECT signature FROM catalogue_meta
            WHERE length(signature)=64 GROUP BY signature HAVING count(*)>1""")
        for event in ('INSERT','UPDATE OF signature'):
            c.execute('CREATE TRIGGER repeated_'+event.split()[0]+' AFTER '+event+""" ON catalogue_meta
                WHEN length(new.signature)=64 AND EXISTS(
                    SELECT 1 FROM catalogue_meta WHERE signature=new.signature AND game_id<>new.game_id)
                BEGIN INSERT INTO repeated_signatures VALUES(new.signature) ON CONFLICT DO NOTHING; END""")

def has_source_index(c):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='library_sources'").fetchone() is not None

def library_count(c,folder=None,scoped=False):
    expr='COALESCE(SUM(games),0) FROM library_sources' if has_source_index(c) else 'COUNT(*) FROM games'
    where=' WHERE folder=?' if folder else ' WHERE folder IN '+CAT_SQL if scoped else ''
    return c.execute('SELECT '+expr+where,(folder,) if folder else ()).fetchone()[0]

def library_folders(c,scoped):
    # Skip entire runs of equal keys even on older databases still being indexed.
    if scoped:
        return sorted(f for f in CAT_FOLDERS if c.execute('SELECT 1 FROM games WHERE folder=? LIMIT 1',(f,)).fetchone())
    result=[]
    row=c.execute('SELECT folder FROM games ORDER BY folder LIMIT 1').fetchone()
    while row and len(result)<1000:
        result.append(row[0])
        row=c.execute('SELECT folder FROM games WHERE folder>? ORDER BY folder LIMIT 1',(row[0],)).fetchone()
    return result

def library_query(q,export=None):
    search=q.get('q',[''])[0][:200];folder=q.get('folder',[''])[0][:80]
    limit=max(1,min(100,int(q.get('limit',['30'])[0])));offset=max(0,min(100000000,int(q.get('offset',['0'])[0])))
    where=[];args=[]
    if folder:where.append('g.folder=?');args.append(folder)
    if search:
        if q.get('search_mode',['all'])[0]=='event':
            for term in search.split()[:12]:
                where.append('instr(lower(g.event),lower(?))');args.append(term)
        else:
            where.append('(instr(lower(g.white),lower(?)) OR instr(lower(g.black),lower(?)) OR instr(lower(g.event),lower(?)))');args.extend([search]*3)
    library_event_filters(q,where,args)
    opening=q.get('opening',[''])[0].strip()[:200]
    if opening:where.append('instr(lower(m.opening),lower(?))>0');args.append(opening)
    for key,column in [('from','m.year'),('to','m.year'),('rating','MIN(m.wr,m.br)')]:
        value=q.get(key,[''])[0]
        if value:
            if not re.fullmatch(r'\d{1,4}',value):raise ValueError('Filtro numérico inválido')
            where.append(column+('<=?' if key=='to' else '>=?'));args.append(int(value))
    for key,column in [('eco','m.eco'),('result','g.result')]:
        value=q.get(key,[''])[0][:20]
        if key=='result' and value=='unknown':where.append("g.result NOT IN ('1-0','0-1','1/2-1/2')")
        elif value:where.append(column+'=?');args.append(value)
    player=q.get('player',[''])[0][:200];color=q.get('color',['all'])[0]
    exact=q.get('player_exact',[''])[0][:200];fide=q.get('fide',[''])[0]
    aliases=list(dict.fromkeys([exact]+q.get('player_alias',[]))) if exact else []
    if len(aliases)>20 or any(not isinstance(x,str) or not x or len(x)>200 or library_name_key(x)!=library_name_key(exact) for x in aliases):raise ValueError('Variantes de nome inválidas')
    if fide and not library_fide_id(fide):raise ValueError('ID FIDE inválido')
    if color not in ('all','white','black'):raise ValueError('Cor inválida')
    if fide:
        expr={'white':'f.white_id=?','black':'f.black_id=?','all':'(f.white_id=? OR f.black_id=?)'}[color]
        where.append(expr);args.extend([fide]*(2 if color=='all' else 1))
    elif exact:
        placeholders=','.join('?' for _ in aliases)
        white='g.white IN ('+placeholders+')';black='g.black IN ('+placeholders+')'
        where.append({'white':white,'black':black,'all':'('+white+' OR '+black+')'}[color]);args.extend(aliases*(2 if color=='all' else 1))
    elif player:
        name=catalogue_name(player)
        if color=='white':where.append('m.wn=?');args.append(name)
        elif color=='black':where.append('m.bn=?');args.append(name)
        else:where.append('(m.wn=? OR m.bn=?)');args.extend([name,name])
    opponent=q.get('opponent',[''])[0][:200]
    outcome=q.get('outcome',[''])[0]
    if outcome not in ('','win','draw','loss'):raise ValueError('Resultado inválido')
    if opponent or outcome:
        if not exact and not fide:raise ValueError('Selecione um jogador para filtrar adversário ou resultado pessoal')
        branches=[];branch_args=[]
        for own,other,win,loss in [('white','black','1-0','0-1'),('black','white','0-1','1-0')]:
            if color not in ('all',own):continue
            if fide:parts=['f.'+own+'_id=?'];branch_args.append(fide)
            else:parts=['g.'+own+' IN ('+','.join('?' for _ in aliases)+')'];branch_args.extend(aliases)
            for term in library_search_name(opponent).split()[:8]:
                parts.append('instr(player_name(g.'+other+'),?)>0');branch_args.append(term)
            if outcome:
                parts.append('g.result=?');branch_args.append({'win':win,'loss':loss,'draw':'1/2-1/2'}[outcome])
            branches.append('('+' AND '.join(parts)+')')
        where.append('('+' OR '.join(branches)+')');args.extend(branch_args)
    pace=q.get('pace',[''])[0]
    if pace not in ('','bullet','blitz','rapid','classical','unknown'):raise ValueError('Ritmo inválido')
    if pace:where.append("COALESCE(t.pace,'unknown')=?");args.append(pace)
    study=q.get('study',[''])[0]
    if study not in ('','analyzed','unreviewed','annotated'):raise ValueError('Filtro de estudo inválido')
    if study=='analyzed':where.append('a.game_id IS NOT NULL')
    has_notes="EXISTS(SELECT 1 FROM review_notes rn WHERE rn.doc='library:'||g.digest AND rn.body<>'')"
    if study=='unreviewed':where.append('a.game_id IS NULL AND s.game_id IS NULL AND NOT '+has_notes)
    if study=='annotated':where.append('(s.game_id IS NOT NULL OR '+has_notes+')')
    collection=q.get('collection',[''])[0][:80]
    if collection:where.append('EXISTS(SELECT 1 FROM catalogue_collections cc WHERE cc.game_id=g.id AND cc.name=?)');args.append(collection)
    scoped=catalogue_only(q)
    unfiltered=not where
    order={'recent':"g.date DESC,g.id DESC",'oldest':"g.date ASC,g.id ASC",'rating':"MIN(m.wr,m.br) DESC,g.date DESC,g.id DESC",'imported':"g.id DESC"}.get(q.get('sort',['imported'])[0])
    if order is None:raise ValueError('Ordenação inválida')
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        c.create_function('player_name',1,library_search_name,deterministic=True)
        library_fide_schema(c)
        catalogue_analysis_schema(c)
        library_pace_schema(c)
        c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY,pgn TEXT NOT NULL)')
        c.create_function('pgn_round',1,library_round,deterministic=True)
        base=' FROM games g LEFT JOIN catalogue_meta m ON m.game_id=g.id LEFT JOIN catalogue_fide f ON f.game_id=g.id LEFT JOIN catalogue_analyses a ON a.game_id=g.id LEFT JOIN official_studies s ON s.game_id=g.id LEFT JOIN catalogue_pace t ON t.game_id=g.id'
        c.execute('BEGIN')
        folders=library_folders(c,scoped)
        if scoped and not folder:
            if len(folders)==1 and unfiltered:
                where.append('g.folder=?')
                args.append(folders[0])
            else:where.append('g.folder IN '+CAT_SQL)
        sql=' WHERE '+' AND '.join(where) if where else ''
        requested=q.get('distinct',['0'])[0]=='1'
        indexed=requested and has_source_index(c)
        candidates='repeated_signatures' if indexed else 'catalogue_meta'
        distinct=requested and bool(c.execute('SELECT 1 FROM '+candidates+' LIMIT 1').fetchone())
        fields='g.id,g.folder,g.white,g.black,g.event,g.date,g.result,m.eco,m.wr,m.br,f.white_id,f.black_id,t.pace,a.game_id IS NOT NULL analyzed,(s.game_id IS NOT NULL OR '+has_notes+') annotated'
        # Keep the initial grouped page on its indexed path, even when scoped.
        # Match both the representative and its count to the same set of sources.
        related=' AND x.folder IN '+CAT_SQL if scoped else ''
        if distinct and unfiltered:
            # Use the signature index to find a representative, without sorting
            # the entire library into window-function partitions.
            canonical=(sql+(" AND " if sql else " WHERE ")+"CASE WHEN m.plies>0 AND length(m.signature)=64 AND "+LIBRARY_COMPLETE_DATE+
                " THEN g.id=(SELECT x.id FROM catalogue_meta z JOIN games x ON x.id=z.game_id "
                "LEFT JOIN official_studies xs ON xs.game_id=x.id LEFT JOIN catalogue_analyses xa ON xa.game_id=x.id "
                "WHERE z.signature=m.signature AND x.date=g.date"+related+" ORDER BY (xs.game_id IS NOT NULL OR EXISTS(SELECT 1 FROM review_notes rn WHERE rn.doc='library:'||x.digest AND rn.body<>'')) DESC,"
                "(xa.game_id IS NOT NULL) DESC,x.id LIMIT 1) ELSE 1 END")
            if export is not None:
                return library_export_write(c,'SELECT g.id'+base+canonical+' ORDER BY '+order+' LIMIT ? OFFSET ?',args,q,export)
            # Count only indexed equivalence groups instead of resolving a representative
            # for every row. Unindexed/undated records each count as one.
            raw_total=library_count(c,scoped=scoped)
            candidate_sql='repeated_signatures r CROSS JOIN catalogue_meta m ON m.signature=r.signature' if indexed else 'catalogue_meta m'
            duplicates=c.execute("SELECT COALESCE(SUM(n-1),0) FROM (SELECT COUNT(*) n FROM "+candidate_sql+" CROSS JOIN games g ON g.id=m.game_id WHERE m.plies>0 AND length(m.signature)=64 AND "+LIBRARY_COMPLETE_DATE+(" AND g.folder IN "+CAT_SQL if scoped else "")+" GROUP BY m.signature,g.date HAVING COUNT(*)>1)").fetchone()[0]
            total=raw_total-duplicates
            rows=[dict(x) for x in c.execute('SELECT '+fields+base+canonical+' ORDER BY '+order+' LIMIT ? OFFSET ?',args+[limit,offset])]
        elif distinct:
            grouping="CASE WHEN m.signature NOT LIKE 'invalid:%' AND length(m.signature)=64 AND "+LIBRARY_COMPLETE_DATE+" THEN m.signature||':'||g.date ELSE 'id:'||g.id END"
            matched='SELECT '+fields+',ROW_NUMBER() OVER(PARTITION BY '+grouping+' ORDER BY (s.game_id IS NOT NULL OR '+has_notes+') DESC,(a.game_id IS NOT NULL) DESC,g.id) rn'+base+sql
            sort={'recent':'date DESC,id DESC','oldest':'date ASC,id ASC','rating':'MIN(wr,br) DESC,date DESC,id DESC','imported':'id DESC'}[q.get('sort',['imported'])[0]]
            if export is not None:
                selected='SELECT id FROM ('+matched+') WHERE rn=1 ORDER BY '+sort+' LIMIT ? OFFSET ?'
                return library_export_write(c,selected,args,q,export)
            total=c.execute('SELECT COUNT(*) FROM ('+matched+') WHERE rn=1',args).fetchone()[0]
            rows=[dict(x) for x in c.execute('SELECT * FROM ('+matched+') WHERE rn=1 ORDER BY '+sort+' LIMIT ? OFFSET ?',args+[limit,offset])]
        else:
            if export is not None:
                return library_export_write(c,'SELECT g.id'+base+sql+' ORDER BY '+order+' LIMIT ? OFFSET ?',args,q,export)
            plain=not re.search(r'\b[mfast]\.',sql)
            source=' FROM games g' if plain else base
            total=library_count(c,scoped=scoped) if unfiltered else c.execute('SELECT COUNT(*)'+source+sql,args).fetchone()[0]
            if plain and 'm.' not in order:
                # Seek with a covering index first. Join only the visible page.
                page='SELECT g.id FROM games g'+sql+' ORDER BY '+order+' LIMIT ? OFFSET ?'
                page_args=args
                if scoped and unfiltered and len(folders)>1 and order.startswith('g.date'):
                    direction='DESC' if order.startswith('g.date DESC') else 'ASC'
                    page=' UNION ALL '.join('SELECT id,date FROM games WHERE folder=?' for _ in folders)
                    page='SELECT id FROM ('+page+' ORDER BY date '+direction+',id '+direction+' LIMIT ? OFFSET ?)'
                    page_args=folders
                query='SELECT '+fields+base+' WHERE g.id IN ('+page+') ORDER BY '+order
                rows=[dict(x) for x in c.execute(query,page_args+[limit,offset])]
            else:
                rows=[dict(x) for x in c.execute('SELECT '+fields+base+sql+' ORDER BY '+order+' LIMIT ? OFFSET ?',args+[limit,offset])]
        library_add_rounds(c,rows)
        if distinct:
            for item in rows:
                match=c.execute("SELECT signature FROM catalogue_meta WHERE game_id=? AND plies>0 AND length(signature)=64",(item['id'],)).fetchone()
                if match and re.fullmatch(r'\d{4}\.\d{2}\.\d{2}',item['date']):
                    count=c.execute('SELECT COUNT(*) FROM catalogue_meta z JOIN games x ON x.id=z.game_id WHERE z.signature=? AND x.date=?'+related,(match[0],item['date'])).fetchone()[0]
                    if count>1:item.update(duplicate_signature=match[0],duplicate_count=count)
        return {'rows':rows,'total':total,'folders':folders,'distinct':requested}

def library_export_write(c,selected,args,q,out):
    """Bounded-memory PGN export using precisely the same filters as library_query."""
    amount=int(q.get('export_count',['50000'])[0]);start=int(q.get('export_offset',['0'])[0])
    if not 1<=amount<=50000 or not 0<=start<=100000000:raise ValueError('Exporte de 1 a 50000 partidas por lote')
    # Fetch original PGNs in the order selected, in small batches. One read snapshot.
    if not c.in_transaction:c.execute('BEGIN')
    cursor=c.execute(selected,args+[amount,start])
    count=0;written=0
    while True:
        ids=[r[0] for r in cursor.fetchmany(100)]
        if not ids:break
        rows={r['id']:r['pgn'] for r in c.execute('SELECT id,full_pgn(id,pgn) pgn FROM games WHERE id IN ('+','.join('?' for _ in ids)+')',ids)}
        block=b''.join((rows[i].rstrip()+'\n\n').encode('utf-8') for i in ids)
        if count%1000==0:library_require_space(len(block))
        out.write(block);count+=len(ids);written+=len(block)
    return {'count':count,'bytes':written}

def library_game(id):
    with closing(game_library_conn()) as c:
        row=c.execute('SELECT * FROM games WHERE id=?',(int(id),)).fetchone()
        if row is None:raise ValueError('Partida não encontrada')
        result=dict(row)
        result['pgn']=c.execute('SELECT full_pgn(id,pgn) FROM games WHERE id=?',(int(id),)).fetchone()[0]
        result['round']=library_round(result['pgn'])
        return result


def repair_profile(body):
    """Explicit restore of a dated snapshot to a fresh DB, preserving the old DB."""
    if not isinstance(body,dict) or body.get('confirm')!='RESTAURAR':raise ValueError('Confirmação necessária')
    date=body.get('date','')
    state=profile_backup_read(date)
    if not isinstance(state,dict) or type(state.get('rating')) not in (int,float) or not 0<=state['rating']<=4000 or not isinstance(state.get('history'),list) or len(state['history'])>100000:raise ValueError('Backup de perfil inválido')
    for key in ('skills','cards','favorites','rushErrors','preferences'):
        if key in state and not isinstance(state[key],dict):raise ValueError('Backup inválido: '+key)
    for x in state['history']:
        if not isinstance(x,dict) or type(x.get('ok')) is not bool or not isinstance(x.get('puzzle'),dict):raise ValueError('Histórico inválido')
        p=x['puzzle']
        if not all(isinstance(p.get(k),str) for k in ('id','fen','moves','themes')) or type(p.get('rating')) not in (int,float):raise ValueError('Exercício inválido')
    payload=json.dumps(state,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if len(payload.encode('utf-8'))>updates.MAX-1024:raise ValueError('Backup excede limite')
    revision=int(time.time()*1000)
    with PROFILE_LOCK:
        import tempfile
        quarantine=Path(tempfile.mkdtemp(prefix='profile-before-restore-',dir=DATA))
        temp=quarantine/'recovered.sqlite'
        with closing(sqlite3.connect(temp)) as c:
            with c:
                c.execute('CREATE TABLE profile(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,payload TEXT NOT NULL,previous TEXT)')
                c.execute('INSERT INTO profile VALUES(1,?,?,NULL)',(revision,payload))
            if c.execute('PRAGMA quick_check(1)').fetchone()[0]!='ok':raise ValueError('Falha na validação do banco restaurado')
        moved=[]
        try:
            for path in (PROFILE,Path(str(PROFILE)+'-wal'),Path(str(PROFILE)+'-shm'),Path(str(PROFILE)+'-journal')):
                if path.exists():
                    dst=quarantine/path.name;os.replace(path,dst);moved.append((path,dst))
            os.replace(temp,PROFILE)
        except BaseException:
            for path,dst in reversed(moved):
                if dst.exists():os.replace(dst,path)
            raise
        return {'restored':True,'revision':revision,'quarantine':str(quarantine)}

def diagnostics():
    results={}
    for name,path in [('perfil',PROFILE),('exercicios',DB),('biblioteca',game_library_path()),('cache',DATA/'review-cache.sqlite')]:
        if not path.is_file():results[name]={'state':'ausente'};continue
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=3)) as c:
                answer=c.execute('PRAGMA quick_check(1)').fetchone()[0]
            results[name]={'state':'ok' if answer=='ok' else 'erro','bytes':path.stat().st_size}
        except (sqlite3.Error,OSError):results[name]={'state':'erro'}
    return {'version':updates.version(),'cpu':os.cpu_count() or 1,'engine':engine.engine_info().get('state'),'engine_session':engine.session_diagnostics(),'databases':results,'free':shutil.disk_usage(DATA).free}


# Official broadcast archive: independent of application releases and personal studies.
BROADCAST_BASE='https://database.lichess.org/broadcast/'
BROADCAST_LOCK=threading.Lock()
BROADCAST_STATE={'phase':'idle','message':'Ative a sincronização para baixar partidas oficiais.','added':0,'archives':0,'total':0}
BROADCAST_WAKE=threading.Event()
BROADCAST_PERIOD=24*60*60
BROADCAST_ACTIVE=None


def broadcast_stop(mode):
    with BROADCAST_LOCK:
        if BROADCAST_ACTIVE and BROADCAST_ACTIVE[0]==mode:
            BROADCAST_ACTIVE[1].set()

def broadcast_queue_schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS broadcast_queue(name TEXT PRIMARY KEY,state TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS broadcast_queue_settings(id INTEGER PRIMARY KEY CHECK(id=1),paused INTEGER NOT NULL)")

def broadcast_queue_status(c):
    broadcast_queue_schema(c)
    row=c.execute('SELECT paused FROM broadcast_queue_settings WHERE id=1').fetchone()
    return {'paused':bool(row and row[0]),'pending':c.execute("SELECT COUNT(*) FROM broadcast_queue WHERE state='pending'").fetchone()[0]}

def broadcast_queue_pending():
    with closing(game_library_conn()) as c:
        broadcast_queue_schema(c)
        paused=c.execute('SELECT paused FROM broadcast_queue_settings WHERE id=1').fetchone()
        if paused and paused[0]:return []
        return [r[0] for r in c.execute("SELECT name FROM broadcast_queue WHERE state='pending' ORDER BY name DESC")]

def broadcast_queue_complete(names):
    if not names:return
    with closing(game_library_conn()) as c:
        with c:
            broadcast_queue_schema(c)
            c.executemany("UPDATE broadcast_queue SET state='done' WHERE name=? AND state='pending'",[(name,) for name in names])

def broadcast_queue_config(body):
    action=body.get('action') if isinstance(body,dict) else None
    if action not in ('pause','resume','cancel'):raise ValueError('Ação de fila inválida')
    with closing(game_library_conn()) as c:
        with c:
            broadcast_queue_schema(c)
            c.execute('INSERT INTO broadcast_queue_settings VALUES(1,?) ON CONFLICT(id) DO UPDATE SET paused=excluded.paused',(int(action=='pause'),))
            if action=='cancel':c.execute("UPDATE broadcast_queue SET state='cancelled' WHERE state='pending'")
        result=broadcast_queue_status(c)
    if action=='resume':BROADCAST_WAKE.set()
    else:broadcast_stop('manual')
    return result

def broadcast_enabled(c):
    c.execute('CREATE TABLE IF NOT EXISTS broadcast_settings(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL)')
    row=c.execute('SELECT enabled FROM broadcast_settings WHERE id=1').fetchone()
    return bool(row and row[0])


def downloads_snapshot():
    """Lightweight status: no count(*) or access to the game database."""
    with BROADCAST_LOCK:monthly=dict(BROADCAST_STATE)
    with HIST_LOCK:historic=dict(HIST_STATE)
    with LUMBRA_LOCK:lumbra=dict(LUMBRA_STATE)
    with TB_LOCK:tables=dict(TB_STATE)
    with LOCK:puzzles=dict(job)
    return {'monthly':monthly,'historic':historic,'lumbra':lumbra,'tables':tables,'puzzles':puzzles,'engine':dict(engine.INSTALL_STATE),'update':updates.download_status()}

def broadcast_status():
    with BROADCAST_LOCK:
        result=dict(BROADCAST_STATE)
        result['stop_requested']=bool(BROADCAST_ACTIVE and BROADCAST_ACTIVE[1].is_set())
    with closing(game_library_conn()) as c:
        c.execute('CREATE TABLE IF NOT EXISTS broadcast_archives(name TEXT PRIMARY KEY, sha TEXT NOT NULL)')
        result['enabled']=broadcast_enabled(c)
        result['installed']=c.execute('SELECT COUNT(*) FROM broadcast_archives').fetchone()[0]
        result['games']=library_count(c,'Oficial · Lichess')
        result['queue']=broadcast_queue_status(c)
        result['latest_month']=c.execute('SELECT MAX(name) FROM broadcast_archives').fetchone()[0]
        result['latest_game']=c.execute("SELECT MAX(date) FROM games WHERE folder='Oficial · Lichess' AND date GLOB '[0-9][0-9][0-9][0-9].[0-9][0-9].[0-9][0-9]'").fetchone()[0]
    return result

def broadcast_config(enabled):
    if type(enabled) is not bool:raise ValueError('Configuração inválida')
    with closing(game_library_conn()) as c:
        with c:
            c.execute('CREATE TABLE IF NOT EXISTS broadcast_settings(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL)')
            c.execute('INSERT INTO broadcast_settings VALUES(1,?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled',(int(enabled),))
    if enabled:BROADCAST_WAKE.set()
    else:broadcast_stop('automatic')
    return broadcast_status()

def broadcast_manifest(raw):
    entries={}
    for line in raw.splitlines():
        m=re.fullmatch(r'([a-fA-F0-9]{64})\s+\*?(lichess_db_broadcast_\d{4}-(?:0[1-9]|1[0-2])\.pgn\.zst)',line.strip())
        if m:entries[m[2]]=m[1].lower()
    if not entries:raise ValueError('Manifesto oficial vazio ou inválido')
    return entries

def broadcast_request(name,offset=0):
    if name!='sha256sums.txt' and not re.fullmatch(r'lichess_db_broadcast_\d{4}-(?:0[1-9]|1[0-2])\.pgn\.zst',name):raise ValueError('Arquivo não autorizado')
    url=BROADCAST_BASE+name
    headers={'User-Agent':'CAISSA Database (Galileu42/caissa)','Accept-Encoding':'identity'}
    if offset:
        if name=='sha256sums.txt' or type(offset) is not int or not 0<offset<256*1024**2:raise ValueError('Posição de download inválida')
        headers['Range']=f'bytes={offset}-'
    response=urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=60)
    if response.geturl()!=url:
        response.close();raise ValueError('Redirecionamento inesperado')
    return response

BROADCAST_READER_LOCK=threading.Lock()

# Serialize reader installation for both features.
_original_tb_reader_install=tb_reader_install
def tb_reader_install():
    with BROADCAST_READER_LOCK:return _original_tb_reader_install()

def broadcast_parser():
    reader=DATA/'syzygy-reader'
    if reader.is_dir() and str(reader) not in sys.path:sys.path.insert(0,str(reader))
    try:import chess.pgn
    except ImportError:
        tb_reader_install()
        if str(reader) not in sys.path:sys.path.insert(0,str(reader))
        import importlib
        importlib.invalidate_caches()
        import chess.pgn
    return chess.pgn

def competition_exclusion(headers):
    """Reject unmistakable ordinary platform games, not verified tournament broadcasts.
    Historical metadata may be incomplete; this is not proof of FIDE accreditation.
    """
    event=' '.join(headers.get('Event','').casefold().split())
    if re.fullmatch(r'(?:rated|casual|unrated) (?:(?:ultra)?bullet|blitz|rapid|classical|correspondence|standard)(?: game)?',event):
        return True
    if re.search(r'(?:^|\s)(?:sim(?:ul(?:taneous)?)?\d*|exhibition|friendly game)(?:\s|$)',event):
        return True
    if re.fullmatch(r"(?:internet|online) (?:blitz|bullet|rapid|casual)(?: \d+(?:\+\d+)?['’]?)?",event):
        return True
    site=headers.get('Site','').strip()
    # Generic Chess.com exports may have only the site or put the URL in Link.
    generic=event in ('','?','-','live chess','daily chess','online chess','chess.com','casual game','rated game','unrated game')
    # A historical file or OTB filename alone is not evidence of a competition.
    # Reject unnamed/generic events on new imports; retain existing records.
    if generic or event in ('unknown','n/a','none','private game','training game','practice game','friendly','casual','rated','unrated'):
        return True
    for value in (site,headers.get('Link','').strip()):
        if re.fullmatch(r'(?:https?://)?(?:www\.)?lichess\.org/[A-Za-z0-9]{8}(?:[A-Za-z0-9]{4})?(?:/(?:white|black))?/?(?:[?#].*)?',value,re.I):
            return True
    return False

class ImportLines:
    """Count normalized lines consumed by python-chess, including separators."""
    def __init__(self,stream):
        self.stream=stream
        self.count=0

    def readline(self):
        line=self.stream.readline()
        if line:self.count+=1
        return line

def import_resume_schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS import_resume(
        source TEXT PRIMARY KEY, lines INTEGER NOT NULL, seen INTEGER NOT NULL, rejected INTEGER NOT NULL)""")

def broadcast_import_stream(stream,filename,digest,pgn_module,folder='Oficial · Lichess',before_year=None,attribution=None,progress=None,stop=None,resume_key=None):
    import hashlib
    added=rejected=seen=committed=0
    if folder==HIST_FOLDER:stream=FigsharePgnStream(stream)
    if resume_key:
        # Only callers that verified the archive identity may opt in.
        stream=ImportLines(stream)
        with closing(game_library_conn()) as c:
            import_resume_schema(c)
            checkpoint=c.execute('SELECT lines,seen,rejected FROM import_resume WHERE source=?',(resume_key,)).fetchone()
        if checkpoint:
            lines,seen,rejected=checkpoint
            committed=seen
            if lines<seen or not 0<=rejected<=seen:raise ValueError('Marcador de importação inválido')
            if progress:progress(seen,0,rejected)
            # Replay decompression, not the PGN parser or the SQLite inserts.
            for n in range(lines):
                if n%4096==0:broadcast_check_stop(stop)
                if not stream.readline():raise ValueError('Arquivo terminou antes do ponto de retomada')
    batch=[]
    def flush():
        nonlocal added,committed
        if not batch and (not resume_key or committed==seen):return
        library_require_space(sum(len(row[-1].encode('utf-8')) for row in batch)*3)
        with closing(game_library_conn()) as c:
            with c:
                added+=c.executemany('INSERT OR IGNORE INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',batch).rowcount
                if resume_key:
                    c.execute('INSERT OR REPLACE INTO import_resume VALUES(?,?,?,?)',(resume_key,stream.count,seen,rejected))
        committed=seen
        batch.clear()
    # Parse outside write transactions, preserving interactive analysis during imports.
    while True:
        if stop and stop.is_set():
            flush()
            if progress:progress(seen,added,rejected)
            raise InterruptedError('Importação pausada')
        if seen and seen%1000==0:
            flush()
            if progress:progress(seen,added,rejected)
            if stop and stop.is_set():raise InterruptedError('Importação pausada')
        game=pgn_module.read_game(stream)
        if game is None:break
        seen+=1
        h=game.headers
        if competition_exclusion(h):rejected+=1;continue
        if before_year is not None:
            year=re.match(r'^(\d{4})\.',h.get('Date',''))
            if not year or not 1<=int(year[1])<before_year:rejected+=1;continue
        if game.errors or h.get('Result') not in ('1-0','0-1','1/2-1/2') or h.get('Variant','Standard') not in ('Standard','Chess','Normal') or not game.board().is_valid():
            rejected+=1;continue
        moves=' '.join(m.uci() for m in game.mainline_moves())
        if not moves:rejected+=1;continue
        meta=[h.get(k,'?')[:200] for k in ('White','Black','Event','Date','Result')]
        identity=json.dumps([*meta,h.get('Round','?'),h.get('Site','?'),game.board().fen(),moves],ensure_ascii=False,separators=(',',':'))
        key=hashlib.sha256((('lumbra-nc\0' if folder=='Histórico · Não comercial' else 'official-broadcast\0')+identity).encode()).hexdigest()
        if attribution:
            game.headers['CaissaSource']=attribution[0]
            game.headers['CaissaLicense']=attribution[1]
        pgn=game.accept(pgn_module.StringExporter(headers=True,variations=False,comments=False))
        if len(pgn)>150000:rejected+=1;continue
        batch.append((key,folder,*meta,pgn))
        if len(batch)>=100:flush()
    flush()
    if progress:progress(seen,added,rejected)
    if filename:
        with closing(game_library_conn()) as c:
            with c:
                c.execute('CREATE TABLE IF NOT EXISTS broadcast_archives(name TEXT PRIMARY KEY, sha TEXT NOT NULL)')
                c.execute('INSERT INTO broadcast_archives VALUES(?,?) ON CONFLICT(name) DO UPDATE SET sha=excluded.sha',(filename,digest))
                if resume_key:c.execute('DELETE FROM import_resume WHERE source=?',(resume_key,))
    return added,rejected

def broadcast_check_stop(stop):
    if stop and stop.is_set():raise InterruptedError('Transferência interrompida')


@contextmanager
def archive_output(path,offset):
    # A mirror may ignore Range and then fail before the previous offset.
    # Keep the longer prefix for this immutable (digest-keyed) archive.
    previous=path.stat().st_size if path.exists() else 0
    if offset or not previous:
        with path.open('ab' if offset else 'wb') as output:yield output
        return
    fresh=path.with_suffix('.restart')
    try:
        with fresh.open('wb') as output:yield output
    finally:
        if fresh.is_file() and fresh.stat().st_size>=previous:os.replace(fresh,path)
        else:fresh.unlink(missing_ok=True)

def broadcast_cached_download(name,digest,stop=None):
    import hashlib
    if not re.fullmatch(r'lichess_db_broadcast_\d{4}-(?:0[1-9]|1[0-2])\.pgn\.zst',name) or not re.fullmatch('[a-f0-9]{64}',digest):
        raise ValueError('Identidade de arquivo inválida')
    limit=256*1024**2
    folder=DATA/'monthly-cache';folder.mkdir(exist_ok=True)
    path=folder/(name+'.'+digest+'.part')
    def checksum():
        h=hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):
                broadcast_check_stop(stop)
                h.update(block)
        return h.hexdigest()
    broadcast_check_stop(stop)
    offset=path.stat().st_size if path.exists() else 0
    if offset and offset<=limit and checksum()==digest:return path
    if offset>=limit:
        path.unlink();offset=0
    library_require_space()
    broadcast_progress(download_bytes=offset,download_total=0)
    try:
        response=broadcast_request(name,offset) if offset else broadcast_request(name)
    except urllib.error.HTTPError as exc:
        if not offset or exc.code!=416:raise
        broadcast_check_stop(stop)
        offset=0;response=broadcast_request(name)
    with response:
        broadcast_check_stop(stop)
        status=response.getcode()
        total=0
        if status==206:
            m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',response.headers.get('Content-Range',''))
            if not m or int(m[1])!=offset or int(m[2])+1!=int(m[3]) or not offset<int(m[3])<=limit:
                raise ValueError('Faixa de download incompatível; arquivo parcial preservado')
            total=int(m[3])
            if response.headers.get('Content-Length') and int(response.headers['Content-Length'])!=total-offset:
                raise ValueError('Tamanho incompatível com a faixa mensal')
        elif status==200:
            offset=0
            length=response.headers.get('Content-Length')
            if length and length.isdigit():
                total=int(length)
                if total>limit:raise ValueError('Arquivo mensal excede o limite')
        else:raise ValueError('Resposta inesperada do servidor')
        size=offset
        with archive_output(path,offset) as out:
            while True:
                broadcast_check_stop(stop)
                block=response.read(256*1024)
                if not block:break
                size+=len(block)
                if size>limit or (total and size>total):raise ValueError('Arquivo mensal excede o tamanho esperado')
                library_require_space(len(block));out.write(block)
                broadcast_progress(download_bytes=size,download_total=total)
    broadcast_check_stop(stop)
    if total and size!=total:raise ValueError('Download incompleto; progresso preservado')
    if path.stat().st_size!=size:raise ValueError('Download incompleto. Parcial anterior preservado.')
    if checksum()!=digest:
        path.unlink(missing_ok=True);raise ValueError('SHA-256 incorreto: '+name)
    return path

def broadcast_import_file(name,digest,pgn_module,stop=None,progress=None):
    import zstandard
    path=broadcast_cached_download(name,digest,stop)
    broadcast_check_stop(stop)
    if progress:broadcast_progress(stage='import',message='Importando partidas no acervo local…')
    with path.open('rb') as temp:
        with zstandard.ZstdDecompressor().stream_reader(temp,read_across_frames=True) as binary:
            with io.TextIOWrapper(binary,encoding='utf-8-sig',errors='strict') as stream:
                result=broadcast_import_stream(stream,name,digest,pgn_module,attribution=RECENT_SOURCE,stop=stop,progress=progress,
                                               resume_key="monthly-v1:"+name+":"+digest)
    path.unlink(missing_ok=True)
    return result

def broadcast_progress(**changes):
    with BROADCAST_LOCK:BROADCAST_STATE.update(changes)

def broadcast_sync(selected=None):
    global BROADCAST_ACTIVE
    mode='automatic' if selected is None else 'manual'
    stop=threading.Event()
    with BROADCAST_LOCK:
        BROADCAST_ACTIVE=(mode,stop)
    added=rejected=0
    broadcast_progress(phase='running',mode=mode,stage='manifest',month=None,message='Consultando o manifesto Lichess…',
                       added=0,archives=0,total=0,download_bytes=0,download_total=0,file_seen=0,file_added=0)
    try:
        if selected is None:
            with closing(game_library_conn()) as c:
                if not broadcast_enabled(c):raise InterruptedError()
        elif not selected.intersection(broadcast_queue_pending()):
            raise InterruptedError()
        broadcast_check_stop(stop)
        with broadcast_request('sha256sums.txt') as response:
            raw=response.read(128*1024+1)
        broadcast_check_stop(stop)
        if len(raw)>128*1024:raise ValueError('Manifesto excede limite')
        entries=broadcast_manifest(raw.decode('ascii'))
        with closing(game_library_conn()) as c:
            c.execute('CREATE TABLE IF NOT EXISTS broadcast_archives(name TEXT PRIMARY KEY, sha TEXT NOT NULL)')
            known=dict(c.execute('SELECT name,sha FROM broadcast_archives'))
        if selected is not None:broadcast_queue_complete([name for name in selected if name in entries and known.get(name)==entries[name]])
        pending=[(name,entries[name]) for name in sorted(entries,reverse=True) if known.get(name)!=entries[name] and (selected is None or name in selected)]
        broadcast_progress(total=len(pending))
        parser=broadcast_parser() if pending else None
        failures=[]
        if selected is not None:failures.extend(name+': não consta no manifesto atual' for name in sorted(selected-set(entries)))
        for i,(name,digest) in enumerate(pending):
            broadcast_check_stop(stop)
            broadcast_progress(stage='download',month=name[21:28],message='Baixando o arquivo mensal…',
                               archives=i,download_bytes=0,download_total=0,file_seen=0,file_added=0)
            def report(seen,new,ignored):
                broadcast_progress(file_seen=seen,file_added=new,added=added+new,message='Importando partidas no acervo local…')
            try:
                a,b=broadcast_import_file(name,digest,parser,stop,report);added+=a;rejected+=b
                broadcast_queue_complete([name])
            except urllib.error.HTTPError as exc:
                # Respect rate limits; leave pending files for the next scheduled run.
                if exc.code==429:raise
                failures.append(name+': HTTP '+str(exc.code))
            except (ValueError,UnicodeError) as exc:failures.append(name+': '+str(exc))
            broadcast_progress(added=added,archives=i+1)
            if i+1<len(pending) and stop.wait(1):raise InterruptedError()
        if failures:
            broadcast_progress(phase='error',message=f'{added} novas partidas · {rejected} registros ignorados · {len(failures)} arquivos pendentes. '+failures[0])
        else:
            broadcast_progress(phase='done',message=f'Acervo atualizado · {added} novas partidas · {rejected} registros não importados.',last_success=datetime.now(timezone.utc).isoformat())
    except InterruptedError:
        message='Fila manual interrompida.' if selected is not None else 'Sincronização automática pausada.'
        broadcast_progress(phase='paused',message=message+' Arquivos parciais e partidas já gravadas foram preservados.')
    except Exception as exc:broadcast_progress(phase='error',message=str(exc))
    finally:
        with BROADCAST_LOCK:
            BROADCAST_ACTIVE=None


BROADCAST_RUN_LOCK=threading.Lock()

def broadcast_available():
    with broadcast_request('sha256sums.txt') as response:entries=broadcast_manifest(response.read(128*1024).decode('ascii'))
    with closing(game_library_conn()) as c:
        c.execute('CREATE TABLE IF NOT EXISTS broadcast_archives(name TEXT PRIMARY KEY, sha TEXT NOT NULL)')
        installed=dict(c.execute('SELECT name,sha FROM broadcast_archives'))
        broadcast_queue_schema(c)
        queued={r[0] for r in c.execute("SELECT name FROM broadcast_queue WHERE state='pending'")}
    return {'rows':[{'name':name,'month':name[21:28],'installed':installed.get(name)==digest,'queued':name in queued} for name,digest in sorted(entries.items(),reverse=True)]}

def broadcast_manual(body):
    selected=body.get('names')
    if not isinstance(selected,list) or not 1<=len(selected)<=500 or any(not isinstance(x,str) or not re.fullmatch(r'lichess_db_broadcast_\d{4}-(?:0[1-9]|1[0-2])\.pgn\.zst',x) for x in selected):raise ValueError('Selecione arquivos mensais válidos')
    with closing(game_library_conn()) as c:
        with c:
            broadcast_queue_schema(c)
            c.executemany("INSERT INTO broadcast_queue VALUES(?,'pending') ON CONFLICT(name) DO UPDATE SET state='pending'",[(name,) for name in set(selected)])
        status=broadcast_queue_status(c)
    if not status['paused']:BROADCAST_WAKE.set()
    return {'accepted':True,'queue':status}

def broadcast_loop():
    # One worker, serialized downloads; retry automatically next day or on manual request.
    while True:
        BROADCAST_WAKE.clear()
        try:
            selected=broadcast_queue_pending()
            with closing(game_library_conn()) as c:
                enabled=broadcast_enabled(c)
            if (selected or enabled) and BROADCAST_RUN_LOCK.acquire(False):
                try:broadcast_sync(set(selected) if selected else None)
                finally:BROADCAST_RUN_LOCK.release()
        except Exception as exc:broadcast_progress(phase='error',message=str(exc))
        BROADCAST_WAKE.wait(BROADCAST_PERIOD)


def official_study_read(id):
    with closing(game_library_conn()) as c:
        c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY, pgn TEXT NOT NULL)')
        row=c.execute('SELECT pgn FROM official_studies WHERE game_id=?',(int(id),)).fetchone()
        return {'pgn':row[0] if row else None}

def official_study_write(body):
    if not isinstance(body,dict) or type(body.get('id')) is not int or not isinstance(body.get('pgn'),str) or not 1<=len(body['pgn'])<=150000:
        raise ValueError('Estudo inválido')
    with closing(game_library_conn()) as c:
        with c:
            c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY, pgn TEXT NOT NULL)')
            if not c.execute("SELECT 1 FROM games WHERE id=? AND folder IN ('Oficial · Lichess','Histórico · PGN','Histórico · Figshare','Histórico · Não comercial')",(body['id'],)).fetchone():raise ValueError('Partida oficial não encontrada')
            c.execute('INSERT INTO official_studies VALUES(?,?) ON CONFLICT(game_id) DO UPDATE SET pgn=excluded.pgn',(body['id'],body['pgn']))
    return {'saved':True}

# Independent personal notebook: identity is stable across library copies.
def review_note_key(doc,slot=None):
    if not isinstance(doc,str) or not re.fullmatch(r'(library|game|position):[0-9a-f]{64}',doc):
        raise ValueError('Identidade do estudo inválida')
    if slot is not None and (not isinstance(slot,str) or len(slot)>160 or (slot!='general' and not re.fullmatch(r'p:(?:0|[1-9][0-9]{0,3}):[1-8prnbqkPRNBQK/]+ [wb] [-KQkq]+ [-a-h1-8]+ [0-9]+ [0-9]+',slot))):
        raise ValueError('Identidade da posição inválida')
    return doc,slot

def review_note_values(body):
    if not isinstance(body,dict):raise ValueError('Anotação inválida')
    doc,slot=review_note_key(body.get('doc'),body.get('slot'))
    if slot is None:raise ValueError('Posição não informada')
    title,label,text=body.get('title'),body.get('label'),body.get('body')
    if not isinstance(title,str) or len(title)>500 or not isinstance(label,str) or len(label)>300 or not isinstance(text,str) or len(text)>(100000 if slot=='general' else 50000):
        raise ValueError('Anotação excede o limite')
    if '\x00' in title+label+text:raise ValueError('Caractere inválido')
    return doc,slot,title,label,text

def review_notes_read(q):
    doc,slot=review_note_key(q.get('doc',[''])[0],q.get('slot',[None])[0])
    with closing(game_library_conn()) as c:
        if slot is not None:
            row=c.execute('SELECT body,revision,updated FROM review_notes WHERE doc=? AND slot=?',(doc,slot)).fetchone()
            return dict(row) if row else {'body':'','revision':0,'updated':0}
        if q.get('export',[''])[0]=='1':
            size=c.execute("SELECT COALESCE(SUM(length(CAST(body AS BLOB))+length(CAST(label AS BLOB))+length(CAST(title AS BLOB))+256),0) FROM review_notes WHERE doc=? AND body<>''",(doc,)).fetchone()[0]
            if size>10*1024**2:raise ValueError('Exportação acima de 10 MiB; use o backup da biblioteca.')
            rows=[dict(r) for r in c.execute("SELECT slot,title,label,body,revision,updated FROM review_notes WHERE doc=? AND body<>'' ORDER BY slot",(doc,))]
        else:
            rows=[dict(r) for r in c.execute("SELECT slot,label,substr(body,1,180) preview,updated FROM review_notes WHERE doc=? AND body<>'' ORDER BY slot LIMIT 1001",(doc,))]
        return {'rows':rows[:1000],'more':len(rows)>1000}

def review_note_write(body):
    doc,slot,title,label,text=review_note_values(body)
    rev=body.get('revision')
    if type(rev) is not int or not 0<=rev<2**53-1:raise ValueError('Revisão inválida')
    with closing(game_library_conn()) as c:
        with c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT body,revision,updated FROM review_notes WHERE doc=? AND slot=?',(doc,slot)).fetchone()
            current=row['revision'] if row else 0
            if current!=rev:
                return {'saved':False,'conflict':True,'revision':current}
            if row is None and c.execute('SELECT count(*) FROM review_notes WHERE doc=?',(doc,)).fetchone()[0]>=1000:
                raise ValueError('Limite de 1000 anotações por estudo')
            now=int(time.time())
            c.execute('INSERT INTO review_notes VALUES(?,?,?,?,?,?,?) ON CONFLICT(doc,slot) DO UPDATE SET title=excluded.title,label=excluded.label,body=excluded.body,revision=excluded.revision,updated=excluded.updated',(doc,slot,title,label,text,current+1,now))
            return {'saved':True,'revision':current+1,'updated':now}

def study_tablebase_auto(fen):
    try:return study_tablebase(fen,False)
    except (ValueError,OSError,ImportError):
        return study_tablebase(fen,True)



# Local historical import: the user supplies a lawful PGN; do not redistribute unknown-license collections.
def history_import(body):
    if not isinstance(body,dict) or not isinstance(body.get('pgn'),str) or not 1<=len(body['pgn'])<=8*1024*1024:raise ValueError('PGN de até 8 MiB por lote')
    pgn=broadcast_parser()
    added,rejected=broadcast_import_stream(io.StringIO(body['pgn']),None,None,pgn,'Histórico · PGN')
    return {'added':added,'rejected':rejected}


# Open historic corpus: fetch pinned dataset version metadata, verify publisher MD5,
# retain the downloaded archive until a successful import and keep source attribution.
HIST_ARTICLE='https://api.figshare.com/v3/articles/4276523/versions/1'
HIST_LEGACY_ARTICLE='https://api.figshare.com/v2/articles/4276523/versions/1'
HIST_FOLDER='Histórico · Figshare'
HIST_SOURCE='Schaigorodsky, Perotti & Billoni (2016), Chess Database, doi:10.6084/m9.figshare.4276523.v1; linha principal adaptada'
HIST_LICENSE='CC BY 4.0 https://creativecommons.org/licenses/by/4.0/'
HIST_LIMIT=4*1024**3
HIST_LOCK=threading.Lock()
HIST_STOP=threading.Event()
HIST_STATE={'phase':'idle','message':'Acervo histórico de 1783–2009 disponível para importação.','bytes':0,'total_bytes':0,'seen':0,'added':0,'rejected':0}

class HistoricRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        parsed=urlparse(newurl);host=parsed.hostname or ''
        if parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443) or not (host=='44c1cec316ec56bca76dfd65d2882b20.r2.cloudflarestorage.com' or host=='figshare.com' or host.endswith('.figshare.com') or host.endswith('.figshareusercontent.com') or (host.endswith('.amazonaws.com') and ('s3' in host or 'figshare' in host))):
            raise ValueError('Redirecionamento de arquivo histórico não autorizado: '+host)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

HIST_PACK_URL='https://github.com/Galileu42/caissa/releases/download/data-historical-v1/figshare-4276523-v1.zip'

class HistoricPackRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        parsed=urlparse(newurl)
        if parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443) or parsed.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'):
            raise ValueError('Destino do pacote histórico não autorizado')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def historic_open(url,offset=0):
    opener=urllib.request.build_opener(HistoricPackRedirect() if url==HIST_PACK_URL else HistoricRedirect())
    headers={'User-Agent':'CAISSA/'+updates.version(),'Accept-Encoding':'identity'}
    if offset:
        if type(offset) is not int or not 0<offset<HIST_LIMIT:raise ValueError('Posição de download inválida')
        headers['Range']=f'bytes={offset}-'
    return opener.open(urllib.request.Request(url,headers=headers),timeout=60)

def historic_license_ok(value):
    if isinstance(value,str):value={'name':value,'url':value}
    if not isinstance(value,dict):return False
    name=re.sub(r'[\s_-]+',' ',str(value.get('name','')).strip().lower())
    url=str(value.get('url',''))
    return name in ('cc by 4.0','creative commons attribution 4.0 international') or bool(re.fullmatch(r'https?://creativecommons\.org/licenses/by/4\.0/?',url))

def historic_metadata():
    errors=[]
    for endpoint in (HIST_ARTICLE,HIST_LEGACY_ARTICLE):
        try:
            with historic_open(endpoint) as response:raw=response.read(512*1024+1)
            if len(raw)>512*1024:raise ValueError('Metadados excedem limite')
            d=json.loads(raw)
            if not isinstance(d,dict):raise ValueError('Formato de metadados inesperado')
            if isinstance(d.get('data'),dict):d=d['data']
            license=d.get('license') or {}
            license_missing=not license or isinstance(license,dict) and all(license.get(k) in (None,'') for k in ('value','name','url'))
            if not historic_license_ok(license) and not license_missing:
                raise ValueError('Licença CC BY 4.0 não confirmada pela fonte')
            files=[x for x in d.get('files',[]) if isinstance(x,dict) and x.get('name')=='all.pgn.zip']
            if len(files)!=1:raise ValueError('Arquivo histórico não localizado')
            file=files[0];fid=file.get('id');size=file.get('size');digest=file.get('computed_md5') or file.get('supplied_md5')
            if type(fid) is not int or fid<=0 or type(size) is not int or not 0<size<=HIST_LIMIT or not isinstance(digest,str) or not re.fullmatch(r'[a-fA-F0-9]{32}',digest):
                raise ValueError('Metadados do arquivo histórico inválidos')
            if not historic_license_ok(license):
                # The publisher's version-1 landing page explicitly declares CC BY 4.0.
                # Its API currently returns all-null licence fields. Only accept the
                # exact reviewed public release, never an unknown or conflicting file.
                pinned=(d.get('id')==4276523 and d.get('version')==1 and d.get('doi')=='10.6084/m9.figshare.4276523.v1' and fid==6971717 and size==870891090 and digest.lower()=='90bed9e33640e7eab354a40dfd1eddb8')
                if not pinned:raise ValueError('Licença ausente e versão do arquivo não corresponde ao acervo CC BY 4.0 verificado')
            return {'url':'https://ndownloader.figshare.com/files/'+str(fid),'size':size,'md5':digest.lower()}
        except (OSError,ValueError,TypeError,KeyError) as exc:errors.append(str(exc))
    raise ValueError('Figshare indisponível ou metadados não validados: '+' / '.join(errors)+'; confira a página oficial.')

def historic_progress(**changes):
    with HIST_LOCK:HIST_STATE.update(changes)

# Older readers could record a completed archive even after splitting every
# PGN into headers and moves. Keep that marker and all games, but allow a
# single re-import under the new reader. Game digests are unchanged.
HIST_IMPORT_KEY='figshare-4276523-v1-pgn2'

def historic_status():
    with HIST_LOCK:result=dict(HIST_STATE)
    with closing(game_library_conn()) as c:
        c.execute('CREATE TABLE IF NOT EXISTS historic_archives(name TEXT PRIMARY KEY, digest TEXT NOT NULL)')
        result['complete']=bool(c.execute('SELECT 1 FROM historic_archives WHERE name=?',(HIST_IMPORT_KEY,)).fetchone())
        result['needs_recheck']=not result['complete'] and bool(c.execute("SELECT 1 FROM historic_archives WHERE name='figshare-4276523-v1'").fetchone())
        result['games']=library_count(c,HIST_FOLDER)
        import_resume_schema(c)
        result['resumable_records']=c.execute('SELECT COALESCE(SUM(seen),0) FROM import_resume WHERE source GLOB ?',
            (HIST_IMPORT_KEY+':90bed9e33640e7eab354a40dfd1eddb8:*',)).fetchone()[0]
    return result

def historic_download(meta,dest):
    import hashlib
    expected=meta['size'];digest=meta['md5']
    if type(expected) is not int or not 0<expected<=HIST_LIMIT or not re.fullmatch('[a-f0-9]{32}',digest):raise ValueError('Identidade do arquivo inválida')
    def verified(path):
        if not path.is_file() or path.stat().st_size!=expected:return False
        h=hashlib.md5()
        with path.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):
                if HIST_STOP.is_set():raise InterruptedError('Importação pausada')
                h.update(block)
        return h.hexdigest()==digest
    if verified(dest):return
    temp=dest.with_name(dest.name+'.'+digest+'.part')
    offset=temp.stat().st_size if temp.exists() else 0
    if offset==expected and verified(temp):
        os.replace(temp,dest);return
    if offset>=expected:temp.unlink();offset=0
    library_require_space(expected-offset,minimum=max(10*1024**3,expected*2))
    historic_progress(bytes=offset,total_bytes=expected)
    if HIST_STOP.is_set():raise InterruptedError('Download pausado')
    try:
        response=historic_open(meta['url'],offset) if offset else historic_open(meta['url'])
    except urllib.error.HTTPError as exc:
        if not offset or exc.code!=416:raise
        offset=0;response=historic_open(meta['url'])
    with response:
        code=response.getcode()
        if code==206:
            m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',response.headers.get('Content-Range',''))
            if not m or int(m[1])!=offset or int(m[2])!=expected-1 or int(m[3])!=expected:
                raise ValueError('Faixa histórica incompatível; parcial preservado')
        elif code==200:offset=0
        else:raise ValueError('Resposta histórica inesperada')
        size=offset
        if response.headers.get('Content-Length') and int(response.headers['Content-Length'])!=expected-offset:
            raise ValueError('Tamanho incompatível com a faixa histórica')
        with archive_output(temp,offset) as out:
            for block in iter(lambda:response.read(1024*1024),b''):
                if HIST_STOP.is_set():raise InterruptedError('Download pausado; bytes preservados')
                size+=len(block)
                if size>expected:raise ValueError('Arquivo maior que o tamanho informado')
                library_require_space(len(block));out.write(block)
                historic_progress(bytes=size,total_bytes=expected)
    if size!=expected:raise ValueError('Download incompleto; bytes preservados')
    if not verified(temp):
        temp.unlink(missing_ok=True)
        raise ValueError('MD5 não corresponde à fonte; arquivo temporário inválido descartado. A próxima tentativa reinicia o download.')
    os.replace(temp,dest)

class FigsharePgnStream:
    """Normalize the v1 all.pgn layout one line at a time for python-chess.

    The source has two blank lines before the first move and sometimes a
    blank line before the result. A blank in movetext ends a game in PGN.
    Keep real game boundaries, including a header-only record.
    """
    def __init__(self,stream):
        self.lines=self.normalized(stream)

    @staticmethod
    def normalized(stream):
        in_headers=False
        blank=False
        for line in stream:
            if not line.strip():
                blank=True
                continue
            header=line.startswith('[')
            if blank:
                if in_headers:
                    yield '\n'
                    if header:yield '\n'
                elif line.strip() not in ('1-0','0-1','1/2-1/2','*'):
                    yield '\n'
                blank=False
            in_headers=header
            yield line

    def readline(self):
        return next(self.lines,'')


def import_archive_member(stream,parser,totals,progress,**options):
    # The PGN reader reports per stream; keep archive progress cumulative.
    before=tuple(totals)
    def report(seen,added,rejected):
        totals[:]=[before[0]+seen,before[1]+added,before[2]+rejected]
        if progress:progress(*totals)
    broadcast_import_stream(stream,None,None,parser,progress=report,**options)


def historic_import_zip(path,parser,folder=HIST_FOLDER,attribution=(HIST_SOURCE,HIST_LICENSE),stop=None,progress=None,before_year=2020,resume_prefix=None):
    import zipfile
    totals=[0,0,0]
    with zipfile.ZipFile(path) as archive:
        entries=[x for x in archive.infolist() if not x.is_dir() and x.filename.lower().endswith('.pgn')]
        if not entries or len(entries)>200 or sum(x.file_size for x in entries)>(80 if before_year is None else 16)*1024**3:raise ValueError('ZIP inválido ou acima do limite descomprimido permitido')
        if folder==LUMBRA_FOLDER:
            validate_lumbra_members(item.filename for item in entries)
        for item in entries:
            # No extraction to filesystem; PGN is streamed from the archive.
            with archive.open(item) as binary,io.TextIOWrapper(binary,encoding='utf-8-sig',errors='replace') as stream:
                import_archive_member(stream,parser,totals,progress,folder=folder,
                                      before_year=before_year,attribution=attribution,stop=stop,
                                      resume_key=f'{resume_prefix}:{item.header_offset}:{item.CRC}' if resume_prefix else None)
    return totals[1],totals[2]


def historic_local_import(path,noncommercial=False):
    # Local CLI only: no remote HTTP endpoint may read arbitrary local paths.
    path=Path(path)
    if not path.is_file() or path.suffix.lower() not in ('.pgn','.zip'):raise ValueError('Selecione um PGN ou ZIP já extraído de uma fonte autorizada')
    if noncommercial:validate_lumbra_members([path.name])
    folder=LUMBRA_FOLDER if noncommercial else 'Histórico · PGN'
    source=(LUMBRA_SOURCE,LUMBRA_LICENSE) if noncommercial else None
    parser=broadcast_parser()
    def progress(seen,added,rejected):
        print(f'{seen} lidas | {added} novas | {rejected} ignoradas',flush=True)
        if shutil.disk_usage(DATA).free<512*1024**2:raise ValueError('Espaço livre insuficiente')
    if path.suffix.lower()=='.zip':return historic_import_zip(path,parser,folder,source,progress=progress,before_year=None if noncommercial else 2020)
    with path.open('r',encoding='utf-8-sig',errors='replace') as stream:
        return broadcast_import_stream(stream,None,None,parser,folder,before_year=None if noncommercial else 2020,attribution=source,progress=progress)


# Lumbra imports are local only. The provider requires a human to accept its
# licence and download the archives on its site. Never automate that handshake.
LUMBRA_FOLDER='Histórico · Não comercial'
LUMBRA_SOURCE='Lumbra’s Gigabase © Michael Jansen https://lumbrasgigabase.com/; linha principal adaptada'
LUMBRA_LICENSE='CC BY-NC 4.0 https://creativecommons.org/licenses/by-nc/4.0/'
LUMBRA_LOCK=threading.Lock()
LUMBRA_STOP=threading.Event()
LUMBRA_STATE={'phase':'idle','message':'Baixe o acervo na fonte e selecione o PGN ou ZIP.','bytes':0,'total_bytes':0,'seen':0,'added':0,'rejected':0}
LUMBRA_SESSION=None
LUMBRA_MAX=8*1024**3
LUMBRA_CHUNK=4*1024**2

def lumbra_status():
    with LUMBRA_LOCK:
        result=dict(LUMBRA_STATE)
        staged=lumbra_staged()
        if staged:
            result['staged']={k:staged[k] for k in ('name','size','offset')}
    with closing(game_library_conn()) as c:
        result['games']=library_count(c,LUMBRA_FOLDER)
    result['seven_zip_available']=bool(lumbra_7z_binary())
    return result

def lumbra_archive_name_ok(name):
    # OTB and Online are separate downloads at the provider. Catch obvious
    # selection mistakes before writing to the official historical collection.
    return not re.search(r'(?:^|[^a-z0-9])online(?:$|[^a-z0-9])',name,re.I)

def validate_lumbra_members(names):
    # Check the entire list before committing the first batch of a mixed archive.
    if any(not lumbra_archive_name_ok(name) for name in names):
        raise ValueError('A seleção contém a coleção Online. Escolha OTB Complete ou um período OTB.')

def lumbra_staged():
    """Read only metadata for the single application-owned staging file."""
    try:
        meta=json.loads((DATA/'lumbra-upload.json').read_text(encoding='utf-8'))
        name,size=meta['name'],meta['size']
        if not isinstance(name,str) or len(name)>255 or type(size) is not int or not 0<size<=LUMBRA_MAX:
            return None
        suffix=Path(name).suffix.lower()
        if suffix not in ('.pgn','.zip','.7z'):return None
        path=DATA/('lumbra-upload'+suffix)
        offset=path.stat().st_size
        if not path.is_file() or not 0<=offset<=size:return None
        return dict(name=name,size=size,offset=offset,path=path)
    except (OSError,ValueError,KeyError,TypeError):return None


def lumbra_clear_staged():
    (DATA/'lumbra-upload.json').unlink(missing_ok=True)
    for suffix in ('.pgn','.zip','.7z'):
        (DATA/('lumbra-upload'+suffix)).unlink(missing_ok=True)


def lumbra_begin(body):
    global LUMBRA_SESSION
    import hashlib,secrets
    if not isinstance(body,dict) or body.get('accepted') is not True:raise ValueError('Confirme os termos não comerciais da fonte')
    name=body.get('name','');size=body.get('size')
    if not isinstance(name,str) or len(name)>255 or type(size) is not int or not 0<size<=LUMBRA_MAX:raise ValueError('Arquivo inválido ou acima de 8 GiB')
    suffix=Path(name).suffix.lower()
    if not lumbra_archive_name_ok(name):raise ValueError('Escolha OTB Complete ou um período OTB; não importe a coleção Online.')
    if suffix not in ('.pgn','.zip','.7z'):raise ValueError('Selecione PGN, ZIP ou 7z')
    if suffix=='.7z' and not lumbra_7z_binary():raise ValueError('Instale o 7-Zip oficial uma vez e tente novamente: https://www.7-zip.org/')
    with LUMBRA_LOCK:
        if LUMBRA_STATE['phase'] in ('upload','import'):raise ValueError('Já existe uma importação Lumbra em andamento')
        staged=lumbra_staged()
        restart=body.get('restart') is True
        if staged and staged['offset'] and not restart and (staged['name'],staged['size'])!=(name,size):
            raise ValueError('Existe um arquivo parcial preservado. Selecione o arquivo original ou use Reiniciar envio.')
        path=DATA/('lumbra-upload'+suffix)
        offset=staged['offset'] if staged and not restart and (staged['name'],staged['size'])==(name,size) else 0
        library_require_space(size-offset,minimum=1024**3)
        hashes=[]
        if offset:
            # Verify every previously stored byte in bounded blocks against the
            # file reselected by the browser before it sends any new bytes.
            with path.open('rb') as src:
                while block:=src.read(LUMBRA_CHUNK):hashes.append(hashlib.sha256(block).hexdigest())
        else:
            lumbra_clear_staged()
            path.touch(exist_ok=False)
            library_write_json(DATA/'lumbra-upload.json',{'name':name,'size':size})
        token=secrets.token_hex(24)
        LUMBRA_SESSION={'token':token,'path':path,'size':size,'offset':offset}
        LUMBRA_STOP.clear()
        LUMBRA_STATE.update(phase='upload',message='Conferindo arquivo parcial…' if offset else 'Preparando arquivo local…',bytes=offset,total_bytes=size,seen=0,added=0,rejected=0)
        return {'token':token,'chunk':LUMBRA_CHUNK,'offset':offset,'prefix_hashes':hashes}

def lumbra_chunk(token,offset,data):
    with LUMBRA_LOCK:
        session=LUMBRA_SESSION
        if LUMBRA_STATE['phase']!='upload' or not session or token!=session['token']:raise ValueError('Sessão de importação inválida')
        if offset!=session['offset'] or not 0<len(data)<=LUMBRA_CHUNK or offset+len(data)>session['size']:raise ValueError('Bloco fora de ordem ou tamanho inválido')
        library_require_space(len(data))
        if session['path'].stat().st_size!=offset:raise ValueError('Arquivo parcial alterado; reinicie o envio.')
        with session['path'].open('ab') as out:out.write(data)
        session['offset']+=len(data);LUMBRA_STATE['bytes']=session['offset']
        return {'offset':session['offset']}

def lumbra_7z_binary():
    for candidate in (shutil.which('7z'),shutil.which('7zz'),str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'7-Zip'/'7z.exe')):
        if candidate and Path(candidate).is_file():return candidate
    return None

def lumbra_import_7z(path,parser,progress=None):
    import subprocess,tempfile
    binary=lumbra_7z_binary()
    if not binary:raise ValueError('7-Zip não encontrado. Instale em https://www.7-zip.org/')
    listing=subprocess.run([binary,'l','-slt','-ba','-sccUTF-8','--',str(path)],capture_output=True,timeout=120,check=True)
    if len(listing.stdout)>2*1024*1024:raise ValueError('Listagem 7z excessiva')
    entries=[]
    for block in re.split(r'\r?\n\r?\n',listing.stdout.decode('utf-8','strict')):
        fields=dict(line.split(' = ',1) for line in block.splitlines() if ' = ' in line)
        name=fields.get('Path','')
        if name.lower().endswith('.pgn') and fields.get('Folder')!='+':
            if fields.get('Encrypted')=='+':raise ValueError('Arquivo 7z contém PGN protegido por senha')
            if name.startswith(('-','@')) or any(ord(ch)<32 for ch in name) or len(name)>512:raise ValueError('Nome PGN inválido')
            entries.append((name,int(fields.get('Size','0'))))
    if not entries or len(entries)>200 or any(n<=0 for _,n in entries) or sum(n for _,n in entries)>80*1024**3:raise ValueError('Acervo 7z vazio ou maior que 80 GiB descomprimidos')
    validate_lumbra_members(name for name,_ in entries)
    totals=[0,0,0]
    for name,_ in entries:
        if LUMBRA_STOP.is_set():raise InterruptedError('Importação pausada')
        with tempfile.TemporaryFile() as errors:
            proc=subprocess.Popen([binary,'x','-so','-spd','-y','--',str(path),name],stdout=subprocess.PIPE,stderr=errors,stdin=subprocess.DEVNULL)
            try:
                with io.TextIOWrapper(proc.stdout,encoding='utf-8-sig',errors='replace') as stream:
                    import_archive_member(stream,parser,totals,progress,folder=LUMBRA_FOLDER,
                                          attribution=(LUMBRA_SOURCE,LUMBRA_LICENSE),stop=LUMBRA_STOP)
                if proc.wait(timeout=30)!=0:raise ValueError('Falha de integridade na descompressão 7z; lotes anteriores preservados')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
    return totals[1],totals[2]

def lumbra_run(path,keep_source=False):
    def report(seen,added,rejected):
        with LUMBRA_LOCK:LUMBRA_STATE.update(seen=seen,added=added,rejected=rejected)
        if shutil.disk_usage(DATA).free<512*1024**2:raise ValueError('Espaço livre insuficiente; lotes concluídos foram preservados')
    try:
        parser=broadcast_parser()
        attribution=(LUMBRA_SOURCE,LUMBRA_LICENSE)
        if path.suffix.lower()=='.zip':
            added,rejected=historic_import_zip(path,parser,LUMBRA_FOLDER,attribution,stop=LUMBRA_STOP,progress=report,before_year=None)
        elif path.suffix.lower()=='.7z':added,rejected=lumbra_import_7z(path,parser,report)
        else:
            with path.open('r',encoding='utf-8-sig',errors='replace') as stream:
                added,rejected=broadcast_import_stream(stream,None,None,parser,LUMBRA_FOLDER,attribution=attribution,stop=LUMBRA_STOP,progress=report)
        with LUMBRA_LOCK:seen=LUMBRA_STATE['seen']
        if not seen or seen==rejected:
            result=dict(phase='error',message='Nenhuma partida válida foi encontrada neste arquivo. Confira a coleção selecionada.',added=added,rejected=rejected)
        else:
            result=dict(phase='done',message='Importação concluída. Duplicatas exatas e partidas inválidas não foram inseridas.',added=added,rejected=rejected)
    except InterruptedError as exc:
        result=dict(phase='paused',message=str(exc))
    except Exception as exc:
        result=dict(phase='error',message=str(exc))
    finally:
        with LUMBRA_LOCK:
            if not keep_source and result['phase']=='done':
                try:
                    staged=lumbra_staged()
                    if staged and staged['path']==path:lumbra_clear_staged()
                    else:path.unlink(missing_ok=True)
                except OSError:pass
            LUMBRA_STATE.update(result)

def lumbra_local_start(body):
    # Explicitly selected local archive. Read in place; never remove or change it.
    if not isinstance(body,dict) or body.get('accepted') is not True:raise ValueError('Confirme a licença não comercial')
    raw=body.get('path')
    if not isinstance(raw,str) or not raw.strip() or len(raw)>1000:raise ValueError('Informe o caminho absoluto do arquivo')
    path=Path(raw.strip().strip('"'))
    if not path.is_absolute() or not path.is_file():raise ValueError('Arquivo local não encontrado')
    path=path.resolve(strict=True)
    if not lumbra_archive_name_ok(path.name):raise ValueError('Escolha OTB Complete ou um período OTB; não importe a coleção Online.')
    if path.suffix.lower() not in ('.pgn','.zip','.7z') or not 0<path.stat().st_size<=LUMBRA_MAX:raise ValueError('Selecione PGN, ZIP ou 7z de até 8 GiB')
    if path.suffix.lower()=='.7z' and not lumbra_7z_binary():raise ValueError('Instale o 7-Zip oficial')
    with LUMBRA_LOCK:
        if LUMBRA_STATE['phase'] in ('upload','import'):raise ValueError('Já existe uma importação Lumbra em andamento')
        library_require_space()
        LUMBRA_STOP.clear()
        LUMBRA_STATE.update(phase='import',message='Lendo arquivo original diretamente, sem criar cópia temporária…',bytes=0,total_bytes=path.stat().st_size,seen=0,added=0,rejected=0)
        threading.Thread(target=lumbra_run,args=(path,True),name='CAISSA-Lumbra-Local',daemon=True).start()
    return {'accepted':True}

def lumbra_finish(body):
    global LUMBRA_SESSION
    with LUMBRA_LOCK:
        session=LUMBRA_SESSION
        if LUMBRA_STATE['phase']!='upload' or not session or body.get('token')!=session['token'] or session['offset']!=session['size']:raise ValueError('Arquivo incompleto ou sessão inválida')
        path=session['path'];LUMBRA_SESSION=None
        LUMBRA_STATE.update(phase='import',message='Validando e importando a coleção selecionada…')
        threading.Thread(target=lumbra_run,args=(path,),name='CAISSA-Lumbra',daemon=True).start()
        return {'accepted':True}

def lumbra_pause():
    global LUMBRA_SESSION
    with LUMBRA_LOCK:
        LUMBRA_STOP.set()
        if LUMBRA_STATE['phase']=='upload' and LUMBRA_SESSION:
            if not LUMBRA_SESSION['offset']:lumbra_clear_staged()
            LUMBRA_SESSION=None
            LUMBRA_STATE.update(phase='paused',message='Envio pausado. Selecione novamente o mesmo arquivo para continuar.')
        return {'accepted':True}


def historic_run(use_pack=False):
    try:
        historic_progress(phase='metadata',message='Consultando acervo histórico…')
        if use_pack:
            meta={'url':HIST_PACK_URL,'size':870891090,'md5':'90bed9e33640e7eab354a40dfd1eddb8'}
        else:meta=historic_metadata()
        with closing(game_library_conn()) as c:
            c.execute('CREATE TABLE IF NOT EXISTS historic_archives(name TEXT PRIMARY KEY, digest TEXT NOT NULL)')
            row=c.execute('SELECT digest FROM historic_archives WHERE name=?',(HIST_IMPORT_KEY,)).fetchone()
            if row and row[0]==meta['md5']:
                historic_progress(phase='done',message='Acervo Figshare já importado.');return
        parser=broadcast_parser();dest=DATA/'figshare-4276523-v1.zip'
        historic_progress(phase='download',message='Baixando acervo de 1783–2009…',total_bytes=meta['size'])
        try:historic_download(meta,dest)
        except InterruptedError:raise
        except (OSError,ValueError) as exc:
            if use_pack:raise
            # Only fall back for this exact public, verified historical edition.
            if meta['size']!=870891090 or meta['md5']!='90bed9e33640e7eab354a40dfd1eddb8' or shutil.disk_usage(DATA).free<10*1024**3:raise
            historic_progress(message='Fonte original indisponível; tentando pacote ZIP do Caissa…',bytes=0)
            try:historic_download(dict(meta,url=HIST_PACK_URL),dest)
            except InterruptedError:raise
            except Exception as backup:
                raise ValueError('Fonte original: '+str(exc)+'; pacote opcional: '+str(backup)) from backup
        historic_progress(phase='import',message='Validando PGNs e importando partidas anteriores a 2020…',bytes=meta['size'])
        examined=0
        def progress(seen,added,rejected):
            nonlocal examined
            examined=seen
            historic_progress(seen=seen,added=added,rejected=rejected)
            if shutil.disk_usage(DATA).free<512*1024**2:raise ValueError('Espaço em disco insuficiente; importação interrompida com segurança')
        prefix=HIST_IMPORT_KEY+':'+meta['md5']
        added,rejected=historic_import_zip(dest,parser,stop=HIST_STOP,progress=progress,resume_prefix=prefix)
        if HIST_STOP.is_set():raise InterruptedError('Importação pausada')
        if not added and examined<=rejected:
            raise ValueError('Nenhuma partida histórica válida foi lida. ZIP preservado para nova verificação.')
        with closing(game_library_conn()) as c:
            with c:
                if not c.execute('SELECT 1 FROM games WHERE folder=? LIMIT 1',(HIST_FOLDER,)).fetchone():
                    raise ValueError('Nenhuma partida histórica válida foi encontrada. ZIP preservado para nova verificação.')
                c.execute('INSERT INTO historic_archives VALUES(?,?) ON CONFLICT(name) DO UPDATE SET digest=excluded.digest',(HIST_IMPORT_KEY,meta['md5']))
                import_resume_schema(c)
                c.execute('DELETE FROM import_resume WHERE source GLOB ?',(prefix+':*',))
        dest.unlink(missing_ok=True)
        historic_progress(phase='done',added=added,rejected=rejected,message='Acervo Figshare importado; partidas inválidas e duplicadas não foram adicionadas.')
    except InterruptedError as exc:historic_progress(phase='paused',message=str(exc))
    except Exception as exc:historic_progress(phase='error',message=str(exc))

def historic_start(use_pack=False):
    with HIST_LOCK:
        if HIST_STATE['phase'] in ('starting','metadata','download','import'):return dict(HIST_STATE)
        HIST_STOP.clear();HIST_STATE.update(phase='starting',message='Preparando acervo histórico…',bytes=0,total_bytes=0,seen=0,added=0,rejected=0)
        threading.Thread(target=historic_run,args=(use_pack,),name='CAISSA-Historical',daemon=True).start()
        return dict(HIST_STATE)

def historic_pause():
    HIST_STOP.set()
    return {'accepted':True}


def position_key(board):
    # Halfmove and fullmove counters do not change the searchable position.
    return ' '.join(board.fen(en_passant='legal').split()[:4])

def library_positions(body):
    if not isinstance(body,dict):raise ValueError('Consulta inválida')
    board=catalogue_board(body.get('fen'))
    mode=body.get('mode','exact')
    if mode not in ('exact','pawns','material','pieces'):raise ValueError('Modo inválido')
    cursor=body.get('cursor',0)
    if type(cursor) is not int or not 0<=cursor<=2**63-1:raise ValueError('Cursor inválido')
    filters={}
    for key,limit in [('q',200),('folder',80),('player',200),('fide',20),('event',200),
                      ('event_text',200),('year',4),('month',7),('round',100)]:
        value=body.get(key,'')
        if not isinstance(value,str) or len(value)>limit:raise ValueError('Filtro inválido')
        filters[key]=[value]
    q,folder,player,fide=(filters[k][0] for k in ('q','folder','player','fide'))
    if fide and not library_fide_id(fide):raise ValueError('ID FIDE inválido')

    where=['g.id>?','g.folder IN '+CAT_SQL]
    args=[cursor]
    if folder:
        where.append('g.folder=?');args.append(folder)
    if fide:
        where.append('EXISTS(SELECT 1 FROM catalogue_fide f WHERE f.game_id=g.id AND (f.white_id=? OR f.black_id=?))')
        args.extend([fide,fide])
    elif player:
        where.append('(g.white=? OR g.black=?)');args.extend([player,player])
    if q:
        where.append('(instr(lower(g.white),lower(?)) OR instr(lower(g.black),lower(?)) OR instr(lower(g.event),lower(?)))')
        args.extend([q,q,q])
    library_event_filters(filters,where,args)
    scope=' WHERE '+' AND '.join(where)
    fields='g.id,g.white,g.black,g.event,g.date,g.result,g.folder'
    indexed_only=mode=='exact' and body.get('indexed') is True
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        library_fide_schema(c)
        c.create_function('pgn_round',1,library_round,deterministic=True)
        if indexed_only:
            rows=c.execute(
                'SELECT '+fields+',MIN(p.ply) ply FROM catalogue_positions p JOIN games g ON g.id=p.game_id'
                +scope+' AND p.k=? GROUP BY g.id ORDER BY g.id LIMIT 201',
                args+[catalogue_key(board)]).fetchall()
            matches=library_add_rounds(c,[dict(r) for r in rows[:200]])
            return {'rows':matches,'cursor':matches[-1]['id'] if matches else cursor,
                    'scanned':len(matches),'more':len(rows)>200,'indexed':True}

        # Keep a stable cursor over candidate games. In exact mode only games
        # outside the index need PGN parsing, even with a partially built index.
        if mode=='exact':
            rows=c.execute(
                'SELECT '+fields+',i.game_id IS NOT NULL AS has_index,'
                '(SELECT MIN(p.ply) FROM catalogue_positions p WHERE p.k=? AND p.game_id=g.id) ply,'
                "CASE WHEN i.game_id IS NULL THEN g.pgn END pgn FROM games g "
                'LEFT JOIN catalogue_indexed i ON i.game_id=g.id'+scope+' ORDER BY g.id LIMIT 201',
                [catalogue_key(board)]+args).fetchall()
        else:
            rows=c.execute(
                'SELECT '+fields+',0 AS has_index,NULL ply,full_pgn(g.id,g.pgn) pgn FROM games g'+scope+' ORDER BY g.id LIMIT 201',
                args).fetchall()
        indexed_matches=library_add_rounds(c,[
            {key:row[key] for key in row.keys() if key not in ('has_index','pgn')}
            for row in rows[:200] if row['has_index'] and row['ply'] is not None])

    matches={row['id']:row for row in indexed_matches}
    parser=broadcast_parser() if any(not row['has_index'] for row in rows[:200]) else None
    target=catalogue_pattern(board,mode)
    for row in rows[:200]:
        cursor=row['id']
        if row['has_index']:continue
        game=parser.read_game(io.StringIO(row['pgn']))
        if game is None or game.errors:continue
        position=game.board()
        moves=iter(game.mainline_moves());ply=0
        while True:
            if catalogue_pattern(position,mode)==target:
                item=dict(row)
                item.pop('has_index')
                item['round']=library_round(item.pop('pgn'))
                item['ply']=ply
                matches[row['id']]=item
                break
            move=next(moves,None)
            if move is None:break
            position.push(move);ply+=1
    return {'rows':[matches[key] for key in sorted(matches)],'cursor':cursor,
            'scanned':min(len(rows),200),'more':len(rows)>200,'indexed':False}

LIVE_LOCK=threading.Lock()
LIVE_CACHE={}
LIVE_RETRY=0

def live_request(path,accept,limit,ttl):
    global LIVE_RETRY
    with LIVE_LOCK:
        now=time.monotonic()
        cached=LIVE_CACHE.get(path)
        if cached and now-cached[0]<ttl:return cached[1]
        if now<LIVE_RETRY:raise ValueError('Lichess pediu uma pausa; aguarde pelo menos um minuto.')
        opener=urllib.request.build_opener(StudyRedirect())
        try:
            headers={'Accept':accept,'User-Agent':'CAISSA/'+updates.version()}
            if path.startswith('/api/broadcast/round/'):
                token=os.environ.get('CAISSA_LICHESS_TOKEN') or recent_preferences()[1]
                if token:headers['Authorization']='Bearer '+token
            req=urllib.request.Request('https://lichess.org'+path,headers=headers)
            with opener.open(req,timeout=20) as response:raw=response.read(limit+1)
        except urllib.error.HTTPError as exc:
            if exc.code==429:LIVE_RETRY=time.monotonic()+60
            raise ValueError('Lichess indisponível (HTTP '+str(exc.code)+')') from None
        if len(raw)>limit:raise ValueError('Resposta de transmissão excede limite')
        if len(LIVE_CACHE)>=32:LIVE_CACHE.pop(next(iter(LIVE_CACHE)))
        LIVE_CACHE[path]=(time.monotonic(),raw)
        return raw


def live_events():
    raw=live_request('/api/broadcast?nb=30&live=true','application/x-ndjson',4*1024*1024,60)
    events=[]
    for line in raw.decode('utf-8').splitlines():
        if not line.strip():continue
        obj=json.loads(line)
        if not isinstance(obj,dict):continue
        tour=obj.get('tour') or {}
        if not isinstance(tour,dict):continue
        rounds=obj.get('rounds') or []
        if not isinstance(rounds,list):continue
        current=[x for x in rounds if isinstance(x,dict) and x.get('ongoing') is True and not x.get('finished')]
        if not current:
            default=obj.get('defaultRoundId')
            current=[x for x in rounds if isinstance(x,dict) and x.get('id')==default and not x.get('finished')]
        for rnd in current:
            rid=rnd.get('id')
            if isinstance(rid,str) and re.fullmatch(r'[A-Za-z0-9]{8}',rid):
                events.append({'id':rid,'event':str(tour.get('name',''))[:200],'round':str(rnd.get('name',''))[:200]})
    return {'rows':events[:100]}

def live_round(id):
    if not isinstance(id,str) or not re.fullmatch(r'[A-Za-z0-9]{8}',id):raise ValueError('ID de rodada inválido')
    raw=live_request('/api/broadcast/round/'+id+'.pgn','application/x-chess-pgn',8*1024*1024,20)
    parser=broadcast_parser();stream=io.StringIO(raw.decode('utf-8-sig'))
    rows=[]
    while len(rows)<500:
        game=parser.read_game(stream)
        if game is None:break
        if game.errors or not game.board().is_valid() or game.headers.get('Variant','Standard') not in ('Standard','Chess','Normal'):continue
        h=game.headers
        rows.append({'white':h.get('White','?'),'black':h.get('Black','?'),'event':h.get('Event','?'),'round':h.get('Round','?'),'date':h.get('Date','?'),'result':h.get('Result','*'),'pgn':game.accept(parser.StringExporter(headers=True,variations=False,comments=False))})
    return {'rows':rows,'source':'Lichess Broadcast','round':id}



def save_remote_game(body):
    rid=body.get('round');index=body.get('index');pgn=body.get('pgn')
    if type(index) is not int or not 0<=index<500 or not isinstance(pgn,str) or len(pgn)>150000:raise ValueError('Partida inválida')
    rows=live_round(rid)['rows']
    if index>=len(rows) or rows[index]['pgn']!=pgn:raise ValueError('A transmissão mudou; consulte novamente')
    if rows[index]['result'] not in ('1-0','0-1','1/2-1/2'):raise ValueError('A partida ainda não terminou')
    added,rejected=broadcast_import_stream(io.StringIO(pgn),None,None,broadcast_parser(),attribution=RECENT_SOURCE)
    return {'added':added,'rejected':rejected}

# Personal near-real-time collection; durable round queue, no cloud or account service.
RECENT_PERIOD=60
RECENT_LOCK=threading.Lock()
RECENT_WAKE=threading.Event()
RECENT_STATE={'phase':'idle','message':'Coleta recente automática ao iniciar o Caissa.','added':0,'last_success':None}
RECENT_MAX_ROUNDS=30
RECENT_SOURCE=('Lichess Broadcast https://lichess.org/broadcast ; linha principal adaptada','CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/')

def recent_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS recent_settings(id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL,token TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS recent_rounds(id TEXT PRIMARY KEY,event TEXT NOT NULL,finished INTEGER NOT NULL,seen INTEGER NOT NULL,checked INTEGER NOT NULL DEFAULT 0,complete INTEGER NOT NULL DEFAULT 0)')
    c.execute('CREATE INDEX IF NOT EXISTS recent_due ON recent_rounds(complete,checked)')

def recent_preferences():
    with closing(game_library_conn()) as c:
        recent_schema(c)
        row=c.execute('SELECT enabled,token FROM recent_settings WHERE id=1').fetchone()
    return (bool(row[0]),row[1]) if row else (True,'')

def recent_status():
    enabled,token=recent_preferences()
    with RECENT_LOCK:result=dict(RECENT_STATE)
    with closing(game_library_conn()) as c:
        recent_schema(c)
        result['pending']=c.execute('SELECT COUNT(*) FROM recent_rounds WHERE complete=0').fetchone()[0]
        result['rounds']=c.execute('SELECT COUNT(*) FROM recent_rounds WHERE complete=1').fetchone()[0]
    result.update(enabled=enabled,token_configured=bool(token or os.environ.get('CAISSA_LICHESS_TOKEN')))
    return result

def recent_config(body):
    if not isinstance(body,dict) or type(body.get('enabled')) is not bool:raise ValueError('Configuração inválida')
    _,token=recent_preferences()
    if 'token' in body:
        token=body['token']
        if not isinstance(token,str) or (token and not re.fullmatch(r'[A-Za-z0-9_-]{10,200}',token)):raise ValueError('Token inválido')
    with closing(game_library_conn()) as c:
        with c:
            recent_schema(c)
            c.execute('INSERT INTO recent_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled,token=excluded.token',(int(body['enabled']),token))
    # Invalidate round caches when credentials change, without exposing credentials to status.
    if 'token' in body:
        with LIVE_LOCK:
            for key in list(LIVE_CACHE):
                if key.startswith('/api/broadcast/round/'):LIVE_CACHE.pop(key,None)
    RECENT_WAKE.set()
    return recent_status()

def recent_discover(raw,now):
    rows={}
    for line in raw.decode('utf-8').splitlines():
        if not line.strip():continue
        obj=json.loads(line)
        if not isinstance(obj,dict):continue
        tour=obj.get('tour') or {}
        rounds=obj.get('rounds') or []
        if not isinstance(tour,dict) or not isinstance(rounds,list):continue
        for rnd in rounds:
            if not isinstance(rnd,dict):continue
            rid=rnd.get('id');finished=rnd.get('finished') is True
            if not isinstance(rid,str) or not re.fullmatch(r'[A-Za-z0-9]{8}',rid):continue
            if not (finished or rnd.get('ongoing') is True):continue
            rows[rid]=(rid,str(tour.get('name',''))[:200],int(finished),now)
    with closing(game_library_conn()) as c:
        with c:
            recent_schema(c)
            c.executemany('INSERT INTO recent_rounds(id,event,finished,seen) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET event=excluded.event,finished=excluded.finished,seen=excluded.seen,complete=CASE WHEN recent_rounds.finished<>excluded.finished THEN 0 ELSE recent_rounds.complete END',rows.values())
    return len(rows)

def recent_due(now):
    with closing(game_library_conn()) as c:
        recent_schema(c)
        # Oldest checks first; completed rounds get one delayed recheck to catch corrections.
        return [dict(row) for row in c.execute('SELECT * FROM recent_rounds WHERE (complete=0 AND checked<=?) OR (complete=1 AND finished=1 AND checked<=? AND seen>=?) ORDER BY complete ASC,checked ASC LIMIT ?', (now-RECENT_PERIOD,now-86400,now-7*86400,RECENT_MAX_ROUNDS))]

def recent_import_round(row,parser,now):
    rid=row['id']
    raw=live_request('/api/broadcast/round/'+rid+'.pgn','application/x-chess-pgn',8*1024*1024,20)
    # Existing importer rejects unfinished (*) games, invalid PGNs and exact duplicates.
    added,rejected=broadcast_import_stream(io.StringIO(raw.decode('utf-8-sig')),None,None,parser,attribution=RECENT_SOURCE)
    with closing(game_library_conn()) as c:
        with c:
            recent_schema(c)
            c.execute('UPDATE recent_rounds SET checked=?,complete=? WHERE id=?',(now,int(bool(row['finished'])),rid))
    return added,rejected

def recent_progress(**changes):
    with RECENT_LOCK:RECENT_STATE.update(changes)

def recent_cycle():
    now=int(time.time())
    recent_progress(phase='running',message='Descobrindo campeonatos oficiais…',added=0)
    try:
        raw=live_request('/api/broadcast?nb=100','application/x-ndjson',8*1024*1024,60)
        recent_discover(raw,now)
        due=recent_due(now)
        if due:
            parser=broadcast_parser()
        added=0;failures=[]
        for row in due:
            if not recent_preferences()[0]:
                recent_progress(phase='idle',message='Coleta recente pausada.');return
            recent_progress(message='Consultando '+row['event'])
            try:
                a,_=recent_import_round(row,parser,int(time.time()));added+=a
                recent_progress(added=added)
            except Exception as exc:
                msg=str(exc);failures.append(msg)
                # Record attempts to avoid starving other rounds. Pending rows are retried.
                with closing(game_library_conn()) as c:
                    with c:c.execute('UPDATE recent_rounds SET checked=? WHERE id=?',(int(time.time()),row['id']))
                if 'HTTP 429' in msg or 'HTTP 401' in msg or 'HTTP 403' in msg or 'pediu uma pausa' in msg:break
            if RECENT_WAKE.wait(1):break
        if failures:recent_progress(phase='error',message=f'{added} novas partidas; haverá nova tentativa. '+failures[0])
        else:recent_progress(phase='done',message=f'{added} novas partidas nesta coleta.',last_success=datetime.now(timezone.utc).isoformat())
    except Exception as exc:recent_progress(phase='error',message=str(exc))

def recent_loop():
    while True:
        RECENT_WAKE.clear()
        try:
            if recent_preferences()[0]:recent_cycle()
            else:recent_progress(phase='idle',message='Coleta recente pausada.')
        except Exception as exc:recent_progress(phase='error',message=str(exc))
        RECENT_WAKE.wait(RECENT_PERIOD)



# Advanced local catalogue. Metadata and position indexes are built incrementally;
# the original games and per-game studies are never rewritten.
CAT_FOLDERS=("Oficial · Lichess","Histórico · PGN","Histórico · Figshare","Histórico · Não comercial")
CAT_SQL="('Oficial · Lichess','Histórico · PGN','Histórico · Figshare','Histórico · Não comercial')"
CAT_LOCK=threading.Lock()
CAT_WAKE=threading.Event()
CAT_STATE={'phase':'idle','message':'Índice incremental disponível.'}

def catalogue_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_meta(game_id INTEGER PRIMARY KEY,wn TEXT NOT NULL,bn TEXT NOT NULL,year INTEGER,wr INTEGER,br INTEGER,eco TEXT NOT NULL,opening TEXT NOT NULL,signature TEXT NOT NULL,plies INTEGER NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS cat_white ON catalogue_meta(wn,year)')
    c.execute('CREATE INDEX IF NOT EXISTS cat_black ON catalogue_meta(bn,year)')
    c.execute('CREATE INDEX IF NOT EXISTS cat_eco ON catalogue_meta(eco,year)')
    c.execute('CREATE INDEX IF NOT EXISTS cat_signature ON catalogue_meta(signature)')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_positions(game_id INTEGER NOT NULL,ply INTEGER NOT NULL,k BLOB NOT NULL,next_move TEXT NOT NULL,PRIMARY KEY(game_id,ply)) WITHOUT ROWID')
    c.execute('CREATE INDEX IF NOT EXISTS cat_pos_key ON catalogue_positions(k,game_id)')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_indexed(game_id INTEGER PRIMARY KEY)')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_settings(id INTEGER PRIMARY KEY CHECK(id=1),positions INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_collections(name TEXT NOT NULL,game_id INTEGER NOT NULL,PRIMARY KEY(name,game_id))')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_watch(k BLOB PRIMARY KEY,fen TEXT NOT NULL,label TEXT NOT NULL,created INTEGER NOT NULL)')

def catalogue_name(name):
    import unicodedata
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',name).casefold()))

def catalogue_key(board):
    import hashlib
    return hashlib.blake2b(position_key(board).encode('ascii'),digest_size=16).digest()

def catalogue_rating(x):
    return int(x) if isinstance(x,str) and re.fullmatch(r'\d{1,4}',x) and 0<int(x)<=4000 else None

def catalogue_record(row,parser,positions=False):
    import hashlib
    g=parser.read_game(io.StringIO(row['pgn']))
    if g is None or g.errors:return None,[]
    h=g.headers;board=g.board();moves=list(g.mainline_moves())
    match=re.match(r'^(\d{4})\.',h.get('Date',''))
    year=int(match[1]) if match and 1<=int(match[1])<=9999 else None
    wn,bn=catalogue_name(row['white']),catalogue_name(row['black'])
    # A conservative candidate identity for review; do not delete or merge studies automatically.
    signature=hashlib.sha256(json.dumps([wn,bn,year,h.get('Result'),position_key(board),[m.uci() for m in moves]],separators=(',',':')).encode()).hexdigest()
    eco=h.get('ECO','').upper()
    if not re.fullmatch(r'[A-E]\d{2}',eco):eco=''
    meta=(row['id'],wn,bn,year,catalogue_rating(h.get('WhiteElo')),catalogue_rating(h.get('BlackElo')),eco,h.get('Opening','')[:200],signature,len(moves))
    keys=[]
    if positions:
        for i,m in enumerate(moves):
            keys.append((row['id'],i,catalogue_key(board),m.uci()));board.push(m)
        keys.append((row['id'],len(moves),catalogue_key(board),''))
    return meta,keys

def catalogue_enabled():
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        row=c.execute('SELECT positions FROM catalogue_settings WHERE id=1').fetchone()
    return bool(row and row[0])

def catalogue_status():
    enabled=catalogue_enabled()
    with CAT_LOCK:d=dict(CAT_STATE)
    with closing(game_library_conn()) as c:
        c.execute('BEGIN')
        # A failed parse leaves a processing marker. It is not usable metadata
        # and has no board positions. Use the signature index for those markers.
        invalid=c.execute("SELECT COUNT(*),COUNT(i.game_id) FROM catalogue_meta m CROSS JOIN games g ON g.id=m.game_id LEFT JOIN catalogue_indexed i ON i.game_id=m.game_id WHERE m.signature GLOB 'invalid:*' AND g.folder IN "+CAT_SQL).fetchone()
        metadata=c.execute('SELECT COUNT(*) FROM catalogue_meta m CROSS JOIN games g ON g.id=m.game_id WHERE g.folder IN '+CAT_SQL).fetchone()[0]
        indexed=c.execute('SELECT COUNT(*) FROM catalogue_indexed i CROSS JOIN games g ON g.id=i.game_id WHERE g.folder IN '+CAT_SQL).fetchone()[0]
        d.update(metadata=metadata-invalid[0],indexed=indexed-invalid[1],invalid=invalid[0],positions=enabled,free=shutil.disk_usage(DATA).free)
        if has_source_index(c):
            d['sources']=[dict(r) for r in c.execute('SELECT * FROM library_sources WHERE folder IN '+CAT_SQL+' ORDER BY folder')]
            for row in d['sources']:
                for key,direction in [('first','ASC'),('last','DESC')]:
                    sql='SELECT date FROM games WHERE folder=? AND date GLOB '+VALID_YEAR_GLOB+' ORDER BY date '+direction+' LIMIT 1'
                    date=c.execute(sql,(row['folder'],)).fetchone() if row['games']>row['undated'] else None
                    row[key]=date[0] if date else None
        else:
            d['sources']=[dict(r) for r in c.execute("""SELECT folder,COUNT(*) games,
                MIN(CASE WHEN date GLOB '[1-9][0-9][0-9][0-9]*' THEN date END) first,
                MAX(CASE WHEN date GLOB '[1-9][0-9][0-9][0-9]*' THEN date END) last,
                SUM(date NOT GLOB '[1-9][0-9][0-9][0-9]*') undated
                FROM games WHERE folder IN """+CAT_SQL+' GROUP BY folder ORDER BY folder')]
        d['total']=sum(row['games'] for row in d['sources'])
    return d

def catalogue_config(body):
    if not isinstance(body,dict) or type(body.get('positions')) is not bool:raise ValueError('Configuração inválida')
    with closing(game_library_conn()) as c:
        with c:
            catalogue_schema(c)
            c.execute('INSERT INTO catalogue_settings VALUES(1,?) ON CONFLICT(id) DO UPDATE SET positions=excluded.positions',(int(body['positions']),))
    CAT_WAKE.set()
    return catalogue_status()

def catalogue_batch(parser,positions=False,limit=100):
    target='catalogue_indexed' if positions else 'catalogue_meta'
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        rows=c.execute('SELECT g.id,g.white,g.black,full_pgn(g.id,g.pgn) pgn FROM games g NOT INDEXED WHERE g.folder IN '+CAT_SQL+' AND g.id>COALESCE((SELECT MAX(game_id) FROM '+target+'),0) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
        if not rows:rows=c.execute('SELECT g.id,g.white,g.black,full_pgn(g.id,g.pgn) pgn FROM games g WHERE g.folder IN '+CAT_SQL+' AND NOT EXISTS(SELECT 1 FROM '+target+' t WHERE t.game_id=g.id) ORDER BY g.id LIMIT ?',(limit,)).fetchall()
    if not rows:return 0
    meta=[];keys=[];done=[]
    for row in rows:
        m,k=catalogue_record(row,parser,positions)
        # Mark malformed legacy records as processed, but don't fabricate metadata.
        if m:meta.append(m);keys.extend(k)
        else:meta.append((row['id'],catalogue_name(row['white']),catalogue_name(row['black']),None,None,None,'','','invalid:'+str(row['id']),0))
        if positions:done.append((row['id'],))
    with closing(game_library_conn()) as c:
        with c:
            catalogue_schema(c)
            c.executemany('INSERT OR IGNORE INTO catalogue_meta VALUES(?,?,?,?,?,?,?,?,?,?)',meta)
            if positions:
                c.executemany('INSERT OR IGNORE INTO catalogue_positions VALUES(?,?,?,?)',keys)
                c.executemany('INSERT OR IGNORE INTO catalogue_indexed VALUES(?)',done)
    return len(rows)

def catalogue_share_moves_batch(limit=100):
    """Lossless physical deduplication of large identical mainlines.
    Retain every source's headers, licence, game ID, studies and analysis.
    Scan incrementally and commit atomically; legacy plain PGNs remain readable.
    """
    import hashlib
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        with c:
            c.execute('INSERT OR IGNORE INTO game_shared_cursor VALUES(1,0)')
            through=c.execute('SELECT through_id FROM game_shared_cursor WHERE id=1').fetchone()[0]
            seeds=c.execute("SELECT g.id,g.date,m.signature FROM catalogue_meta m JOIN games g ON g.id=m.game_id WHERE m.game_id>? ORDER BY m.game_id LIMIT ?",(through,limit)).fetchall()
            groups={(r['signature'],r['date']) for r in seeds if len(r['signature'])==64 and re.fullmatch(r'\d{4}\.\d{2}\.\d{2}',r['date'])}
            for signature,date in groups:
                # Bound memory even for heavily duplicated records.
                copies=c.execute('SELECT g.id,g.pgn FROM catalogue_meta m JOIN games g ON g.id=m.game_id WHERE m.signature=? AND g.date=? ORDER BY g.id LIMIT 201',(signature,date)).fetchall()
                if not 2<=len(copies)<=200:continue
                bodies={}
                for row in copies:
                    if row['pgn'] and row['pgn']!='CAISSA_SHARED_PGN_V1':
                        header,sep,body=row['pgn'].partition('\n\n')
                        if sep and len(body.encode('utf-8'))>=300:
                            bodies.setdefault(body,[]).append((row['id'],header+sep))
                for body,entries in bodies.items():
                    key=hashlib.sha256(body.encode('utf-8')).hexdigest()
                    prior=c.execute('SELECT body FROM game_shared_moves WHERE key=?',(key,)).fetchone()
                    if prior is not None and prior[0]!=body:raise ValueError('Identidade de lances conflitante')
                    if len(entries)<2 and prior is None:continue
                    c.execute('INSERT OR IGNORE INTO game_shared_moves VALUES(?,?)',(key,body))
                    for gid,header in entries:
                        c.execute('INSERT INTO game_shared_pgn VALUES(?,?,?)',(gid,key,header))
                        c.execute("UPDATE games SET pgn='CAISSA_SHARED_PGN_V1' WHERE id=?",(gid,))
            if seeds:c.execute('UPDATE game_shared_cursor SET through_id=? WHERE id=1',(seeds[-1]['id'],))
        return len(seeds)


def library_search_indexes(c):
    # Build once in the catalogue worker, not in the UI request path.
    c.execute('CREATE INDEX IF NOT EXISTS games_event_date ON games(event,date DESC,id DESC)')
    c.execute('CREATE INDEX IF NOT EXISTS games_date_id ON games(date DESC,id DESC)')
    c.execute('CREATE INDEX IF NOT EXISTS games_folder_date ON games(folder,date DESC,id DESC)')
    c.execute('CREATE INDEX IF NOT EXISTS games_white_date ON games(white,date)')
    c.execute('CREATE INDEX IF NOT EXISTS games_black_date ON games(black,date)')
    c.execute('CREATE INDEX IF NOT EXISTS games_result_date ON games(result,date DESC,id DESC)')
    library_source_index(c)

def catalogue_pending(c,target,check_gaps):
    # New rows are cheap to locate. Audit old gaps on startup and periodically.
    scoped=' AND g.folder IN '+CAT_SQL if target!='catalogue_pace' else ''
    if c.execute('SELECT 1 FROM games g NOT INDEXED WHERE g.id>COALESCE((SELECT MAX(game_id) FROM '+target+'),0)'+scoped+' LIMIT 1').fetchone():
        return True
    return check_gaps and bool(c.execute('SELECT 1 FROM games g WHERE NOT EXISTS(SELECT 1 FROM '+target+' t WHERE t.game_id=g.id)'+scoped+' LIMIT 1').fetchone())

def catalogue_loop():
    indexed_path=None
    next_check={}
    while True:
        CAT_WAKE.clear()
        try:
            library_require_space(minimum=2*1024**3)
            with closing(game_library_conn()) as c:
                if indexed_path!=game_library_path():
                    with CAT_LOCK:CAT_STATE.update(phase='running',message='Preparando índices de torneios e datas; pode demorar na primeira vez.')
                    library_search_indexes(c)
                    indexed_path=game_library_path()
                catalogue_schema(c)
                library_fide_schema(c)
                library_pace_schema(c)
                targets=['catalogue_meta','catalogue_fide','catalogue_pace']
                if catalogue_enabled():targets.append('catalogue_indexed')
                pending=set()
                for target in targets:
                    audit=time.monotonic()>=next_check.get(target,0)
                    if catalogue_pending(c,target,audit):
                        pending.add(target)
                    elif audit:next_check[target]=time.monotonic()+600
            if pending:
                parser=broadcast_parser()
                n=catalogue_batch(parser,False) if 'catalogue_meta' in pending else 0
                p=catalogue_batch(parser,True,25) if 'catalogue_indexed' in pending else 0
                n+=library_fide_batch(parser) if 'catalogue_fide' in pending else 0
                n+=library_pace_batch(parser) if 'catalogue_pace' in pending else 0
            else:n=p=0
            n+=catalogue_share_moves_batch()
            with CAT_LOCK:CAT_STATE.update(phase='running' if n or p else 'idle',message='Atualizando índices em lotes.' if n or p else 'Índices atualizados até as partidas disponíveis.')
            CAT_WAKE.wait(.5 if n or p else 30)
        except Exception as exc:
            with CAT_LOCK:CAT_STATE.update(phase='error',message=str(exc))
            CAT_WAKE.wait(60)

def catalogue_collection(body):
    if not isinstance(body,dict) or type(body.get('id')) is not int or not isinstance(body.get('name'),str) or not 1<=len(body['name'].strip())<=80 or type(body.get('add')) is not bool:raise ValueError('Coleção inválida')
    name=body['name'].strip();gid=body['id']
    with closing(game_library_conn()) as c:
        with c:
            catalogue_schema(c)
            if not c.execute('SELECT 1 FROM games WHERE id=?',(gid,)).fetchone():raise ValueError('Partida não encontrada')
            if body['add']:c.execute('INSERT OR IGNORE INTO catalogue_collections VALUES(?,?)',(name,gid))
            else:c.execute('DELETE FROM catalogue_collections WHERE name=? AND game_id=?',(name,gid))
    return {'saved':True}

def catalogue_collections():
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        return {'rows':[dict(r) for r in c.execute('SELECT name,COUNT(*) AS games FROM catalogue_collections GROUP BY name ORDER BY name LIMIT 1000')]}

def catalogue_player(q):
    name=catalogue_name(q.get('name',[''])[0][:200])
    exact=q.get('exact',[''])[0][:200];fide=q.get('fide',[''])[0]
    if fide and not library_fide_id(fide):raise ValueError('ID FIDE inválido')
    if not (name or exact or fide):raise ValueError('Selecione um jogador')
    color=q.get('color',['all'])[0]
    if color not in ('all','white','black'):raise ValueError('Cor inválida')
    own={'white':'f.white_id','black':'f.black_id'} if fide else {'white':'g.white','black':'g.black'} if exact else {'white':'m.wn','black':'m.bn'}
    aliases=list(dict.fromkeys([exact]+q.get('player_alias',[]))) if exact else []
    if len(aliases)>20 or any(not isinstance(x,str) or not x or len(x)>200 or library_name_key(x)!=library_name_key(exact) for x in aliases):raise ValueError('Variantes de nome inválidas')
    value=fide or exact or name
    source=' FROM games g LEFT JOIN catalogue_meta m ON m.game_id=g.id LEFT JOIN catalogue_fide f ON f.game_id=g.id WHERE '+('g.folder IN '+CAT_SQL)+' AND '
    result={'white':{'wins':0,'draws':0,'losses':0,'unknown':0},'black':{'wins':0,'draws':0,'losses':0,'unknown':0}}
    constraints=[];filters=[]
    folder=q.get('folder',[''])[0][:80]
    if folder:constraints.append('g.folder=?');filters.append(folder)
    for key,op in [('from','>='),('to','<=')]:
        val=q.get(key,[''])[0]
        if val:
            if not re.fullmatch(r'[0-9]{4}',val):raise ValueError('Ano inválido')
            constraints.append('substr(g.date,1,4)'+op+'?');filters.append(val)
    event=q.get('event',[''])[0][:200]
    if event:constraints.append('g.event=?');filters.append(event)
    opening_counts={};year_counts={};observed_aliases=set();repertoire=[];opponents=[]
    with closing(game_library_conn()) as c:
        catalogue_schema(c);library_fide_schema(c)
        for side in ('white','black'):
            if color not in ('all',side):continue
            chosen=aliases if exact and not fide else [value]
            where=source+own[side]+' IN ('+','.join('?' for _ in chosen)+')'+(' AND '+' AND '.join(constraints) if constraints else '')
            params=chosen+filters
            for r in c.execute('SELECT g.result,COUNT(*) n'+where+' GROUP BY g.result',params):
                outcome='draws' if r['result']=='1/2-1/2' else 'wins' if r['result']==('1-0' if side=='white' else '0-1') else 'losses' if r['result'] in ('1-0','0-1') else 'unknown'
                result[side][outcome]+=r['n']
            observed_aliases.update(r[0] for r in c.execute('SELECT DISTINCT g.'+side+where+' LIMIT 100',params))
            for r in c.execute("SELECT m.eco,m.opening,COUNT(*) n"+where+" AND m.eco<>'' GROUP BY m.eco,m.opening",params):
                k=(r['eco'],r['opening']);opening_counts[k]=opening_counts.get(k,0)+r['n']
            col='m.wr' if side=='white' else 'm.br'
            for r in c.execute('SELECT m.year,SUM('+col+') total,COUNT('+col+') rated'+where+' AND m.year IS NOT NULL GROUP BY m.year',params):
                n,total=year_counts.get(r['year'],(0,0));year_counts[r['year']]=(n+r['rated'],total+(r['total'] or 0))
            win,loss=('1-0','0-1') if side=='white' else ('0-1','1-0')
            other='black' if side=='white' else 'white'
            stats="COUNT(*) games,SUM(g.result=?) wins,SUM(g.result='1/2-1/2') draws,SUM(g.result=?) losses"
            for r in c.execute('SELECT m.eco,MIN(m.opening) opening,'+stats+where+" AND m.eco<>'' GROUP BY m.eco ORDER BY games DESC,m.eco LIMIT 20",[win,loss]+params):
                item=dict(r);n=item['wins']+item['draws']+item['losses']
                item.update(color=side,score=round(100*(item['wins']+.5*item['draws'])/n,1) if n else None)
                repertoire.append(item)
            for r in c.execute('SELECT g.'+other+' opponent,'+stats+where+' GROUP BY g.'+other+' ORDER BY games DESC,opponent LIMIT 15',[win,loss]+params):
                item=dict(r);item['color']=side;opponents.append(item)
    openings=[{'eco':k[0],'opening':k[1],'n':n} for k,n in sorted(opening_counts.items(),key=lambda item:(-item[1],item[0]))[:20]]
    years=[{'year':y,'rating':round(total/n,1) if n else None,'rated':n} for y,(n,total) in sorted(year_counts.items())]
    return {'name':value,'aliases':sorted(observed_aliases),'results':result,'openings':openings,'years':years,'repertoire':repertoire,'opponents':opponents,'scope':'Acervo local: estatísticas por registro (possíveis duplicatas incluídas); aberturas e ratings dependem dos metadados indexados. IDs são declarações dos PGNs, não certificação FIDE.'}

def catalogue_board(fen):
    if not isinstance(fen,str) or len(fen)>150:raise ValueError('FEN inválida')
    broadcast_parser()
    import chess
    b=chess.Board(fen)
    if not b.is_valid():raise ValueError('Posição ilegal')
    return b

def catalogue_explorer(body):
    b=catalogue_board(body.get('fen'));key=catalogue_key(b)
    name=catalogue_name(str(body.get('name',''))[:200]);exact=str(body.get('exact',''))[:200];fide=body.get('fide','');color=body.get('color','all')
    if color not in ('all','white','black'):raise ValueError('Cor inválida')
    if fide and not library_fide_id(fide):raise ValueError('ID FIDE inválido')
    where="p.k=? AND p.next_move<>''";args=[key]
    value=fide or exact or name
    if value:
        w,b=('fi.white_id','fi.black_id') if fide else ('g.white','g.black') if exact else ('m.wn','m.bn')
        expr={'white':w+'=?','black':b+'=?','all':'('+w+'=? OR '+b+'=?)'}[color]
        where+=' AND '+expr;args.extend([value]*(2 if color=='all' else 1))
    with closing(game_library_conn()) as c:
        catalogue_schema(c);library_fide_schema(c)
        # Use first occurrence in each game so repetitions do not inflate counts.
        rows=[dict(r) for r in c.execute("WITH first AS (SELECT game_id,MIN(ply) ply FROM catalogue_positions WHERE k=? GROUP BY game_id) SELECT p.next_move uci,COUNT(*) n,SUM(g.result='1-0') white,SUM(g.result='1/2-1/2') draws,SUM(g.result='0-1') black FROM first f JOIN catalogue_positions p ON p.game_id=f.game_id AND p.ply=f.ply JOIN games g ON g.id=p.game_id JOIN catalogue_meta m ON m.game_id=g.id LEFT JOIN catalogue_fide fi ON fi.game_id=g.id WHERE "+where+" GROUP BY p.next_move ORDER BY n DESC LIMIT 30",[key]+args)]
    return {'moves':rows,'source':'Índice local (cobertura parcial até concluir a indexação)'}

def catalogue_pattern(board,mode):
    if mode=='pawns':return tuple((s,p.symbol()) for s,p in sorted(board.piece_map().items()) if p.piece_type==1)
    if mode=='material':return tuple(len(board.pieces(p,color)) for color in (True,False) for p in range(1,7))
    if mode=='pieces':return board.board_fen()
    return position_key(board)

def catalogue_watch(body):
    if not isinstance(body,dict) or type(body.get('add')) is not bool:raise ValueError('Operação inválida')
    b=catalogue_board(body.get('fen'));key=catalogue_key(b);label=str(body.get('label','Repertório'))[:100]
    with closing(game_library_conn()) as c:
        with c:
            catalogue_schema(c)
            if body['add']:c.execute('INSERT OR IGNORE INTO catalogue_watch VALUES(?,?,?,?)',(key,b.fen(),label,int(time.time())))
            else:c.execute('DELETE FROM catalogue_watch WHERE k=?',(key,))
    return {'saved':True}

def catalogue_watch_news():
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        rows=[dict(r) for r in c.execute("SELECT DISTINCT w.label,g.id,g.white,g.black,g.event,g.date,g.result FROM catalogue_watch w JOIN catalogue_positions p ON p.k=w.k JOIN games g ON g.id=p.game_id WHERE g.date>=? ORDER BY g.date DESC,g.id DESC LIMIT 100",((datetime.now(timezone.utc).date().isoformat()[:7]).replace('-','.')+'.01',))]
    return {'rows':rows,'scope':'Partidas indexadas do mês atual; correspondência exata, não necessariamente novidade teórica.'}

def catalogue_duplicates():
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        rows=[dict(r) for r in c.execute("SELECT m.signature,MIN(g.id) id,MIN(g.white) white,MIN(g.black) black,g.date,COUNT(*) n FROM catalogue_meta m JOIN games g ON g.id=m.game_id WHERE m.plies>0 AND "+LIBRARY_COMPLETE_DATE+" GROUP BY m.signature,g.date HAVING COUNT(*)>1 ORDER BY n DESC,g.date DESC,MIN(g.id) LIMIT 100")]
    return {'rows':rows,'scope':'Até 100 grupos de registros indexados com mesmos jogadores, lances, resultado e data completa.'}


def catalogue_possible_duplicates():
    """Candidate groups with equal existing signature but different/partial dates.
    No writes or automatic merges. Exact result, year, names and moves still required.
    """
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        rows=[dict(r) for r in c.execute("""SELECT m.signature,MIN(g.id) id,MIN(g.white) white,MIN(g.black) black,
            MIN(g.date) first_date,MAX(g.date) last_date,COUNT(*) n
            FROM catalogue_meta m JOIN games g ON g.id=m.game_id
            WHERE m.plies>=12 AND m.year IS NOT NULL AND length(m.signature)=64
            GROUP BY m.signature HAVING COUNT(DISTINCT g.date)>1
            ORDER BY n DESC,MIN(g.id) LIMIT 100""")]
    return {'rows':rows,'scope':'Possíveis duplicatas com datas diferentes ou incompletas no mesmo ano. Revise as fontes; nada foi mesclado nem apagado.'}

def catalogue_duplicate_group(q):
    signature=q.get('signature',[''])[0]
    date=q.get('date',[''])[0]
    if not re.fullmatch('[0-9a-f]{64}',signature) or (date and not re.fullmatch(r'[0-9]{4}\.[0-9]{2}\.[0-9]{2}',date)):
        raise ValueError('Grupo inválido')
    with closing(game_library_conn()) as c:
        catalogue_schema(c);catalogue_analysis_schema(c)
        c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY,pgn TEXT NOT NULL)')
        rows=[dict(r) for r in c.execute("SELECT g.id,g.white,g.black,g.date,g.event,g.folder,g.result,(s.game_id IS NOT NULL OR EXISTS(SELECT 1 FROM review_notes rn WHERE rn.doc='library:'||g.digest AND rn.body<>'')) annotated,a.game_id IS NOT NULL analyzed FROM catalogue_meta m JOIN games g ON g.id=m.game_id LEFT JOIN official_studies s ON s.game_id=g.id LEFT JOIN catalogue_analyses a ON a.game_id=g.id WHERE m.signature=? AND (?='' OR g.date=?) ORDER BY g.id LIMIT 201",(signature,date,date))]
    return {'rows':rows[:200],'more':len(rows)>200,'scope':'Possíveis equivalências; nenhuma partida será removida ou mesclada automaticamente.'}

def catalogue_analysis_identity():
    path=engine.binary()
    if not path:return None
    st=Path(path).stat()
    return json.dumps([str(Path(path).resolve()),st.st_size,st.st_mtime_ns,engine.TABLEBASE_PATH,[(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in sorted((DATA/'syzygy').glob('*.rtb?'))]],separators=(',',':'))

def catalogue_analysis_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_analyses(game_id INTEGER PRIMARY KEY,identity TEXT NOT NULL,payload TEXT NOT NULL,saved INTEGER NOT NULL)')

def validate_catalogue_scores(scores,minimum=2):
    if not isinstance(scores,list) or not minimum<=len(scores)<=1001:raise ValueError('Avaliações inválidas')
    for row in scores:
        if not isinstance(row,dict) or not isinstance(row.get('lines'),list) or not 1<=len(row['lines'])<=3:raise ValueError('Avaliação inválida')
        for line in row['lines']:
            if not isinstance(line,dict) or line.get('type') not in ('cp','mate') or type(line.get('score')) is not int or type(line.get('depth')) is not int or not isinstance(line.get('pv'),list) or len(line['pv'])>218 or not all(isinstance(x,str) and re.fullmatch('[a-h][1-8][a-h][1-8][qrbn]?',x) for x in line['pv']):raise ValueError('Linha inválida')

def catalogue_checkpoint_schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_checkpoints(game_id INTEGER PRIMARY KEY,digest TEXT NOT NULL,identity TEXT NOT NULL,depth INTEGER NOT NULL,payload TEXT NOT NULL)')
    c.execute('CREATE TRIGGER IF NOT EXISTS checkpoint_game_delete AFTER DELETE ON games BEGIN DELETE FROM catalogue_checkpoints WHERE game_id=OLD.id; END')

def catalogue_checkpoint_save(body):
    if not isinstance(body,dict) or type(body.get('id')) is not int or type(body.get('depth')) is not int or not 1<=body['depth']<=40:raise ValueError('Checkpoint inválido')
    scores=body.get('scores');validate_catalogue_scores(scores,1)
    gid=body['id'];identity=catalogue_analysis_identity()
    if not identity:raise ValueError('Motor indisponível')
    game=library_game(gid);parser=broadcast_parser()
    parsed=parser.read_game(io.StringIO(game['pgn']))
    if parsed is None or parsed.errors or len(scores)>1+sum(1 for _ in parsed.mainline_moves()):raise ValueError('Checkpoint não corresponde à partida')
    payload=json.dumps(scores,separators=(',',':'),allow_nan=False)
    if len(payload.encode())>4*1024**2:raise ValueError('Checkpoint excede 4 MiB')
    with closing(game_library_conn()) as c:
        with c:
            catalogue_checkpoint_schema(c)
            c.execute('INSERT INTO catalogue_checkpoints VALUES(?,?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET digest=excluded.digest,identity=excluded.identity,depth=excluded.depth,payload=excluded.payload',(gid,game['digest'],identity,body['depth'],payload))
    return {'saved':True}

def catalogue_checkpoint_read(gid):
    with closing(game_library_conn()) as c:
        catalogue_checkpoint_schema(c)
        row=c.execute('SELECT p.identity,p.depth,p.payload FROM catalogue_checkpoints p JOIN games g ON g.id=p.game_id AND g.digest=p.digest WHERE g.id=?',(int(gid),)).fetchone()
    if not row or row['identity']!=catalogue_analysis_identity():return {'scores':None}
    return {'depth':row['depth'],'scores':json.loads(row['payload'])}

def catalogue_analysis_save(body):
    if not isinstance(body,dict) or type(body.get('id')) is not int or not isinstance(body.get('scores'),list) or not 2<=len(body['scores'])<=1001:raise ValueError('Análise inválida')
    gid=body['id'];scores=body['scores'];identity=catalogue_analysis_identity()
    if not identity:raise ValueError('Motor indisponível')
    parser=broadcast_parser();game=parser.read_game(io.StringIO(library_game(gid)['pgn']))
    if game is None or game.errors or len(scores)!=1+sum(1 for _ in game.mainline_moves()):raise ValueError('Análise não corresponde à partida')
    validate_catalogue_scores(scores)
    payload=json.dumps(scores,separators=(',',':'),allow_nan=False)
    if len(payload.encode())>4*1024**2:raise ValueError('Análise excede limite de 4 MiB')
    with closing(game_library_conn()) as c:
        with c:
            catalogue_analysis_schema(c)
            if body.get('automatic') is True:
                prior=c.execute('SELECT identity,payload FROM catalogue_analyses WHERE game_id=?',(gid,)).fetchone()
                if prior and prior['identity']==identity:
                    previous=json.loads(prior['payload'])
                    if len(previous)==len(scores) and any(a['lines'][0]['depth']>b['lines'][0]['depth'] for a,b in zip(previous,scores)):
                        return {'saved':False,'kept':True}
            c.execute('INSERT INTO catalogue_analyses VALUES(?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET identity=excluded.identity,payload=excluded.payload,saved=excluded.saved',(gid,identity,payload,int(time.time())))
    return {'saved':True}

def catalogue_analysis_read(gid):
    with closing(game_library_conn()) as c:
        catalogue_analysis_schema(c)
        row=c.execute('SELECT identity,payload,saved FROM catalogue_analyses WHERE game_id=?',(int(gid),)).fetchone()
    if not row:return {'scores':None}
    return {'scores':json.loads(row['payload']),'saved':row['saved'],'compatible':row['identity']==catalogue_analysis_identity()}

CAT_BACKUP_LOCK=threading.Lock()


def catalogue_coverage():
    with closing(game_library_conn()) as c:
        catalogue_schema(c)
        rows=c.execute("""SELECT CASE WHEN lower(g.event) LIKE '%candidate%' OR lower(g.event) LIKE '%candidato%' THEN 'Candidatos' ELSE 'Mundiais' END category,COALESCE(m.year,CASE WHEN substr(g.date,1,4) GLOB '[1-9][0-9][0-9][0-9]' THEN CAST(substr(g.date,1,4) AS INTEGER) ELSE 0 END) year,COUNT(*) games FROM games g LEFT JOIN catalogue_meta m ON m.game_id=g.id WHERE g.folder IN """+CAT_SQL+""" AND (lower(g.event) LIKE '%candidate%' OR lower(g.event) LIKE '%candidato%' OR lower(g.event) LIKE '%world chess champ%' OR lower(g.event) LIKE '%world champ%' OR lower(g.event) LIKE '%w ch%' OR lower(g.event) LIKE '%wch%' OR lower(g.event) LIKE '%campeonato mundial%') GROUP BY 1,2 ORDER BY 1,2""").fetchall()
    return {'rows':[dict(x) for x in rows],'scope':'Estimativa por nome do evento no PGN; inclui possíveis variantes, rápidas e femininos. Não comprova cobertura oficial integral.'}

def catalogue_expected(line):
    import math
    if line['type']=='mate':return float(line['score']>0)
    wdl=line.get('wdl')
    if isinstance(wdl,list) and len(wdl)==3 and all(type(x) is int and x>=0 for x in wdl) and sum(wdl)==1000:return (wdl[0]+wdl[1]/2)/1000
    return 1/(1+math.exp(-.00368208*max(-100000,min(100000,line['score']))))

def catalogue_exercises():
    parser=broadcast_parser()
    with closing(game_library_conn()) as c:
        catalogue_analysis_schema(c)
        rows=c.execute('SELECT full_pgn(g.id,g.pgn) pgn,g.white,g.black,a.payload FROM catalogue_analyses a JOIN games g ON g.id=a.game_id ORDER BY a.saved DESC LIMIT 50').fetchall()
    result={}
    for row in rows:
        game=parser.read_game(io.StringIO(row['pgn']))
        if game is None or game.errors:continue
        scores=json.loads(row['payload']);board=game.board()
        for ply,played in enumerate(game.mainline_moves()):
            if ply>=len(scores):break
            lines=scores[ply]['lines']
            if len(lines)>=2:
                a,b=lines[:2]
                if a['depth']>=16 and a['depth']==b['depth'] and a['pv'] and b['pv'] and a['pv'][0]!=b['pv'][0] and catalogue_expected(a)-catalogue_expected(b)>=.12:
                    if a['pv'][0] in {m.uci() for m in board.legal_moves}:
                        fen=board.fen()
                        result[fen]={'fen':fen,'solution':[a['pv'][0]],'loss':catalogue_expected(a)-catalogue_expected(b),'label':'Posição crítica de partida','source':row['white']+' × '+row['black'],'due':0,'streak':0}
            board.push(played)
    return {'rows':sorted(result.values(),key=lambda x:x['loss'],reverse=True)[:50],'scope':'Até 50 exercícios candidatos de análises já salvas; estimativas Stockfish, não prova de unicidade absoluta.'}

def catalogue_backup(full=False):
    with CAT_BACKUP_LOCK:return _catalogue_backup(full)

def _catalogue_backup(full=False):
    import tempfile
    folder=DATA/'database-backups';folder.mkdir(exist_ok=True)
    dest=folder/('games-'+datetime.now(timezone.utc).strftime('%Y%m%d')+'.sqlite' if full else 'studies-'+datetime.now(timezone.utc).strftime('%Y%m%d')+'.json')
    if full:
        if shutil.disk_usage(DATA).free<game_library_path().stat().st_size+512*1024**2:raise ValueError('Espaço insuficiente para backup integral')
        temp=dest.with_suffix('.tmp')
        try:
            with closing(game_library_conn()) as source,closing(sqlite3.connect(temp)) as out:source.backup(out,pages=256,sleep=.05)
            os.replace(temp,dest)
        finally:temp.unlink(missing_ok=True)
    else:
        with closing(game_library_conn()) as c:
            catalogue_schema(c)
            c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY,pgn TEXT NOT NULL)')
            studies=[dict(r) for r in c.execute('SELECT g.digest,g.folder,full_pgn(g.id,g.pgn) original,s.pgn study FROM official_studies s JOIN games g ON g.id=s.game_id')]
            collections=[dict(r) for r in c.execute('SELECT c.name,g.digest,g.folder,full_pgn(g.id,g.pgn) pgn FROM catalogue_collections c JOIN games g ON g.id=c.game_id')]
            watches=[dict(r) for r in c.execute('SELECT fen,label,created FROM catalogue_watch')]
            catalogue_analysis_schema(c)
            analyses=[dict(r) for r in c.execute('SELECT g.digest,g.folder,full_pgn(g.id,g.pgn) pgn,a.identity,a.payload,a.saved FROM catalogue_analyses a JOIN games g ON g.id=a.game_id')]
            review_notes=[dict(r) for r in c.execute('SELECT * FROM review_notes')]
            notebook_games=[dict(r) for r in c.execute("SELECT DISTINCT g.digest,g.folder,full_pgn(g.id,g.pgn) pgn FROM review_notes n JOIN games g ON g.digest=substr(n.doc,9) WHERE n.doc LIKE 'library:%' AND n.body<>''")]
        temp=dest.with_suffix('.tmp');temp.write_text(json.dumps({'version':1,'studies':studies,'collections':collections,'watches':watches,'analyses':analyses,'review_notes':review_notes,'notebook_games':notebook_games},ensure_ascii=False),encoding='utf-8');os.replace(temp,dest)
    if not full:
        for old in sorted(folder.glob('studies-*.json'),reverse=True)[14:]:old.unlink(missing_ok=True)
    return {'saved':True,'path':str(dest),'bytes':dest.stat().st_size}



EXTERNAL_BACKUP_LOCK=threading.Lock()
EXTERNAL_BACKUP_STATE={'phase':'idle','message':'','path':'','bytes':0}

def external_backup_status():
    with EXTERNAL_BACKUP_LOCK:return dict(EXTERNAL_BACKUP_STATE)

STORAGE_POLICY_LOCK=threading.Lock()
GIB=1024**3

def library_reserve():
    with STORAGE_POLICY_LOCK:
        path=DATA/'library-storage.json'
        if not path.exists():return 0
        value=json.loads(path.read_text(encoding='utf-8')).get('reserve_gib')
        if type(value) is not int or not 0<=value<=100000:raise ValueError('Política de armazenamento inválida')
        return value

def library_storage_config(body):
    if not isinstance(body,dict) or type(body.get('reserve_gib')) is not int or not 0<=body['reserve_gib']<=100000:
        raise ValueError('Informe uma reserva de 0 a 100000 GiB')
    with STORAGE_POLICY_LOCK:
        path=DATA/'library-storage.json'
        temp=path.with_suffix('.tmp')
        try:
            temp.write_text(json.dumps({'reserve_gib':body['reserve_gib']}),encoding='utf-8')
            os.replace(temp,path)
        finally:temp.unlink(missing_ok=True)
    return library_disk_status()

def library_require_space(additional=0,minimum=512*1024**2):
    reserve=library_reserve()*GIB
    library_dir=game_library_path().parent
    free=shutil.disk_usage(DATA).free
    if library_dir!=DATA:free=min(free,shutil.disk_usage(library_dir).free)
    if free<max(minimum,reserve)+additional:
        raise ValueError('Reserva de espaço livre atingida; dados já gravados preservados. Ajuste em Acervo e backups.')

LIBRARY_AUDIT_LOCK=threading.Lock()
LIBRARY_AUDIT={'phase':'idle','message':'','reusable_bytes':0,'page_bytes':0,'issues':[]}

def library_audit_status():
    with LIBRARY_AUDIT_LOCK:return dict(LIBRARY_AUDIT)

def library_audit_run():
    result={'phase':'error','message':'Verificação não concluída','reusable_bytes':0,'page_bytes':0,'issues':[]}
    try:
        path=game_library_path()
        if not path.is_file():raise ValueError('Banco indisponível')
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=30)) as c:
            c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
            page_size=c.execute('PRAGMA page_size').fetchone()[0]
            result['page_bytes']=c.execute('PRAGMA page_count').fetchone()[0]*page_size
            result['reusable_bytes']=c.execute('PRAGMA freelist_count').fetchone()[0]*page_size
            checks=[r[0] for r in c.execute('PRAGMA quick_check(20)')]
            if checks==['ok'] and c.execute("SELECT 1 FROM sqlite_master WHERE name='game_shared_pgn'").fetchone():
                missing=c.execute("SELECT g.id FROM games g LEFT JOIN game_shared_pgn r ON r.game_id=g.id LEFT JOIN game_shared_moves b ON b.key=r.key WHERE g.pgn='CAISSA_SHARED_PGN_V1' AND (r.game_id IS NULL OR b.key IS NULL) LIMIT 1").fetchone()
                if missing:checks=['PGN compartilhado ausente na partida '+str(missing[0])]
                shared=c.execute("SELECT COUNT(*),COALESCE(SUM((n-1)*length(CAST(b.body AS BLOB))),0),COALESCE(SUM(n),0) FROM (SELECT key,COUNT(*) n FROM game_shared_pgn GROUP BY key) r JOIN game_shared_moves b ON b.key=r.key").fetchone()
                result.update(shared_groups=shared[0],shared_move_bytes=shared[1],shared_records=shared[2])
            result.update(phase='done' if checks==['ok'] else 'error',
                message='Verificação rápida SQLite aprovada.' if checks==['ok'] else 'Inconsistências detectadas; preserve a biblioteca e verifique um backup.',
                issues=[] if checks==['ok'] else checks)
    except Exception as exc:result.update(message=str(exc))
    with LIBRARY_AUDIT_LOCK:LIBRARY_AUDIT.update(result)

def library_audit_start():
    with LIBRARY_AUDIT_LOCK:
        if LIBRARY_AUDIT['phase']=='running':return {'accepted':True}
        LIBRARY_AUDIT.update(phase='running',message='Verificando banco em modo somente leitura…',reusable_bytes=0,page_bytes=0,issues=[])
        try:threading.Thread(target=library_audit_run,name='CAISSA-Library-Audit',daemon=True).start()
        except Exception:
            LIBRARY_AUDIT.update(phase='error',message='Não foi possível iniciar a verificação');raise
    return {'accepted':True}

def library_disk_status():
    path=game_library_path()
    def size(p):
        try:return p.stat().st_size
        except FileNotFoundError:return 0
    return {'path':str(path),'bytes':size(path),'wal_bytes':size(path.with_name(path.name+'-wal')),
            'free':shutil.disk_usage(path.parent).free,'staging_free':shutil.disk_usage(DATA).free,'reserve_gib':library_reserve(),'backup':external_backup_status(),'move':library_move_status(),'audit':library_audit_status()}


LIBRARY_MOVE_LOCK=threading.Lock()

def library_write_json(path,value):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    os.replace(temp,path)

def library_move_status():
    with LIBRARY_MOVE_LOCK:
        path=DATA/'library-move.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'phase':'idle'}

def library_move_capacity(parent):
    source=game_library_path()
    if not source.is_file():raise ValueError('Banco de origem indisponível')
    with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        validate_library_location(c,{})
        size=c.execute('PRAGMA page_count').fetchone()[0]*c.execute('PRAGMA page_size').fetchone()[0]
    if shutil.disk_usage(parent).free<size+max(512*1024**2,library_reserve()*GIB):
        raise ValueError('Espaço insuficiente no destino para a biblioteca e a reserva livre')
    return size

def verify_library_copy(source,output):
    if output.execute('PRAGMA quick_check').fetchall()!=[('ok',)] or output.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Cópia não passou na verificação SQLite')
    tables={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    counts={}
    links={'official_studies','catalogue_analyses','catalogue_checkpoints','catalogue_collections','game_shared_pgn'}
    for table in sorted(tables.intersection(links|{'games','catalogue_settings','catalogue_watch','import_resume','broadcast_archives','historic_archives','review_notes'})):
        sql='SELECT count(*) FROM '+table
        counts[table]=source.execute(sql).fetchone()[0]
        if output.execute(sql).fetchone()[0]!=counts[table]:raise ValueError('Contagem divergente em '+table)
        if table in links and output.execute('SELECT 1 FROM '+table+' t LEFT JOIN games g ON g.id=t.game_id WHERE g.id IS NULL LIMIT 1').fetchone():
            raise ValueError('Referência sem partida em '+table)
    if output.execute("""SELECT 1 FROM games g LEFT JOIN game_shared_pgn r ON r.game_id=g.id
        LEFT JOIN game_shared_moves b ON b.key=r.key WHERE g.pgn='CAISSA_SHARED_PGN_V1' AND b.key IS NULL LIMIT 1""").fetchone():
        raise ValueError('PGN compartilhado ausente. Transferência cancelada.')
    if has_source_index(output) and library_count(output)!=counts['games']:
        raise ValueError('Contagem de partidas por fonte inconsistente')
    return counts

def library_move_request(body):
    import uuid
    if not isinstance(body,dict) or body.get('confirm') is not True:raise ValueError('Confirme a transferência')
    with LIBRARY_MOVE_LOCK:
        config=DATA/'library-move.json'
        if body.get('cancel') is True:
            library_write_json(config,{'phase':'cancelled'})
            return {'phase':'cancelled'}
        raw=body.get('directory')
        if not isinstance(raw,str) or not raw.strip() or len(raw)>1000:raise ValueError('Informe uma pasta existente')
        parent=Path(raw.strip())
        if not parent.is_absolute() or not parent.is_dir():raise ValueError('Informe uma pasta absoluta existente')
        size=library_move_capacity(parent)
        state={'phase':'pending','directory':str(parent.resolve()),'request':uuid.uuid4().hex,'bytes':size}
        library_write_json(config,state)
        return state

def apply_library_move():
    """Run only while the normal CAISSA server is stopped and the startup port is reserved."""
    import tempfile
    state=library_move_status()
    if state.get('phase')!='pending':return state
    parent=Path(state['directory']);config=DATA/'library-move.json'
    try:
        pointer=DATA/'library-location.json'
        if pointer.exists() and json.loads(pointer.read_text(encoding='utf-8')).get('request')==state['request']:
            load_library_location()
            state.update(phase='done',path=str(game_library_path()))
        else:
            if not parent.is_absolute() or not parent.is_dir():raise ValueError('Disco de destino indisponível')
            previous=json.loads(pointer.read_text(encoding='utf-8')) if pointer.exists() else None
            state['bytes']=library_move_capacity(parent)
            with closing(game_library_conn()) as source:
                source.execute('BEGIN')
                staging=Path(tempfile.mkdtemp(prefix='CAISSA-migracao-',dir=parent))
                target=staging/'games.sqlite'
                with closing(sqlite3.connect(target)) as output:
                    source.backup(output,pages=256,sleep=.05)
                    output.execute('PRAGMA journal_mode=DELETE')
                    state['verified']=verify_library_copy(source,output)
                    with output:
                        output.execute('CREATE TABLE IF NOT EXISTS library_identity(id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL)')
                        output.execute('INSERT OR REPLACE INTO library_identity VALUES(1,?)',(state['request'],))
            final=parent/('CAISSA-ativa-'+staging.name.rsplit('-',1)[-1])
            staging.rename(final);target=final/'games.sqlite'
            library_write_json(pointer,{'path':str(target),'request':state['request'],'identity':state['request']})
            try:load_library_location()
            except Exception:
                if previous is not None:library_write_json(pointer,previous)
                else:pointer.unlink(missing_ok=True)
                raise
            state.update(phase='done',path=str(target),message='Biblioteca conferida e transferida. Original preservado.')
    except Exception as exc:
        state.update(phase='error',message=str(exc))
    with LIBRARY_MOVE_LOCK:library_write_json(config,state)
    return state

def external_backup_run(parent,compact=False):
    import tempfile
    staging=None
    def progress(**kwargs):
        with EXTERNAL_BACKUP_LOCK:EXTERNAL_BACKUP_STATE.update(kwargs)
    try:
        with closing(game_library_conn()) as source:
            page_size=source.execute('PRAGMA page_size').fetchone()[0]
            estimate=source.execute('PRAGMA page_count').fetchone()[0]*page_size
            if shutil.disk_usage(parent).free<estimate+512*1024**2:
                raise ValueError('Espaço livre insuficiente no destino')
            staging=Path(tempfile.mkdtemp(prefix='CAISSA-incompleto-',dir=parent))
            dest=staging/'games.sqlite'
            if compact:
                progress(message='Criando uma cópia compactada independente…')
                source.execute('VACUUM INTO ?',(str(dest),))
            with closing(sqlite3.connect(dest)) as output:
                if not compact:
                    def report(status,remaining,total):
                        progress(message='Copiando biblioteca…',bytes=max(0,total-remaining)*page_size)
                    source.backup(output,pages=256,progress=report,sleep=.05)
                output.execute('PRAGMA journal_mode=DELETE')
                progress(message='Verificando integridade do SQLite…')
                if output.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:
                    raise ValueError('A cópia não passou na verificação SQLite')
            size=dest.stat().st_size
            (staging/'manifest.json').write_text(json.dumps({'format':'caissa-library-sqlite-v1','created':datetime.now(timezone.utc).isoformat(),'bytes':size,'file':'games.sqlite','compacted':compact},ensure_ascii=False),encoding='utf-8')
            target=parent/('CAISSA-biblioteca-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+staging.name.rsplit('-',1)[-1])
            staging.rename(target);staging=None
            progress(phase='done',message=('Cópia compactada' if compact else 'Biblioteca copiada')+' e verificada. Original preservado.',path=str(target),bytes=size)
    except Exception as exc:
        progress(phase='error',message=str(exc))
    finally:
        if staging is not None:shutil.rmtree(staging,ignore_errors=True)

def external_backup_start(body):
    if not isinstance(body,dict) or body.get('confirm') is not True:
        raise ValueError('Confirme a exportação integral')
    raw=body.get('directory')
    if not isinstance(raw,str) or not raw.strip() or len(raw)>1000:
        raise ValueError('Informe uma pasta de destino existente')
    path=Path(raw.strip())
    if not path.is_absolute() or not path.is_dir():
        raise ValueError('Informe uma pasta absoluta existente')
    parent=path.resolve(strict=True)
    compact=body.get('compact',False)
    if type(compact) is not bool:raise ValueError('Modo de exportação inválido')
    with EXTERNAL_BACKUP_LOCK:
        if EXTERNAL_BACKUP_STATE['phase']=='running':raise ValueError('Uma exportação já está em andamento')
        EXTERNAL_BACKUP_STATE.update(phase='running',message='Preparando cópia…',path='',bytes=0)
        try:threading.Thread(target=external_backup_run,args=(parent,compact),name='CAISSA-External-Backup',daemon=True).start()
        except Exception:
            EXTERNAL_BACKUP_STATE.update(phase='error',message='Não foi possível iniciar a exportação');raise
    return {'accepted':True}

def catalogue_backups_list():
    folder=DATA/'database-backups'
    rows=[{'name':p.name,'bytes':p.stat().st_size} for p in sorted(folder.glob('studies-*.json'),reverse=True) if re.fullmatch(r'studies-\d{8}\.json',p.name)]
    return {'rows':rows[:14]}

def catalogue_restore(body):
    # Restore only locally generated study snapshots, never arbitrary filesystem paths.
    if not isinstance(body,dict) or body.get('confirm') is not True or not isinstance(body.get('name'),str) or not re.fullmatch(r'studies-\d{8}\.json',body['name']):raise ValueError('Selecione um backup local e confirme a restauração')
    path=DATA/'database-backups'/body['name']
    with CAT_BACKUP_LOCK:
        if not path.is_file() or path.is_symlink() or path.stat().st_size>128*1024**2:raise ValueError('Backup indisponível ou maior que 128 MiB')
        d=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(d,dict) or d.get('version')!=1:raise ValueError('Formato de backup inválido')
    for k in ('studies','collections','watches','analyses','review_notes','notebook_games'):
        if not isinstance(d.get(k,[]),list) or len(d.get(k,[]))>100000:raise ValueError('Backup inválido')
    parser=broadcast_parser();restored={'games':0,'studies':0,'collections':0,'watches':0,'analyses':0,'review_notes':0,'skipped':0}
    prepared={}
    # Parse and validate originals outside the write transaction.
    for kind in ('studies','collections','analyses','notebook_games'):
        for x in d.get(kind,[]):
            if not isinstance(x,dict):raise ValueError('Registro inválido')
            digest=x.get('digest');folder=x.get('folder');pgn=x.get('original') if kind=='studies' else x.get('pgn')
            if not isinstance(digest,str) or not re.fullmatch(r'[a-f0-9]{64}',digest) or folder not in CAT_FOLDERS or not isinstance(pgn,str) or not 1<=len(pgn)<=150000:raise ValueError('Partida de backup inválida')
            if digest in prepared:
                if prepared[digest][0]!=folder or prepared[digest][-1]!=pgn:raise ValueError('Originais conflitantes no backup')
                continue
            game=parser.read_game(io.StringIO(pgn))
            if game is None or game.errors or not game.board().is_valid() or not list(game.mainline_moves()):raise ValueError('PGN original inválido no backup')
            h=game.headers;prepared[digest]=(folder,*[h.get(k,'?')[:200] for k in ('White','Black','Event','Date','Result')],pgn)
    with closing(game_library_conn()) as c:
        with c:
            catalogue_schema(c);catalogue_analysis_schema(c)
            c.execute('CREATE TABLE IF NOT EXISTS official_studies(game_id INTEGER PRIMARY KEY,pgn TEXT NOT NULL)')
            ids={}
            for digest,row in prepared.items():
                restored['games']+=c.execute('INSERT OR IGNORE INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',(digest,*row)).rowcount
                g=c.execute('SELECT id,folder,full_pgn(id,pgn) pgn FROM games WHERE digest=?',(digest,)).fetchone()
                if g and g['folder']==row[0] and g['pgn']==row[-1]:ids[digest]=g['id']
            for x in d.get('studies',[]):
                gid=ids.get(x['digest']);pgn=x.get('study')
                if not gid or not isinstance(pgn,str) or not 1<=len(pgn)<=150000:restored['skipped']+=1;continue
                before=c.total_changes;c.execute('INSERT OR IGNORE INTO official_studies VALUES(?,?)',(gid,pgn));n=c.total_changes-before;restored['studies']+=n;restored['skipped']+=1-n
            for x in d.get('collections',[]):
                gid=ids.get(x['digest']);name=x.get('name')
                if not gid or not isinstance(name,str) or not 1<=len(name.strip())<=80:restored['skipped']+=1;continue
                before=c.total_changes;c.execute('INSERT OR IGNORE INTO catalogue_collections VALUES(?,?)',(name.strip(),gid));restored['collections']+=c.total_changes-before
            for x in d.get('watches',[]):
                if not isinstance(x,dict) or not isinstance(x.get('label'),str) or not isinstance(x.get('fen'),str) or type(x.get('created')) is not int:restored['skipped']+=1;continue
                try:b=catalogue_board(x['fen'])
                except ValueError:restored['skipped']+=1;continue
                before=c.total_changes;c.execute('INSERT OR IGNORE INTO catalogue_watch VALUES(?,?,?,?)',(catalogue_key(b),b.fen(),x['label'][:100],x['created']));restored['watches']+=c.total_changes-before
            # Saved analyses can be recovered only when structurally valid; existing ones win.
            for x in d.get('analyses',[]):
                gid=ids.get(x['digest']);payload=x.get('payload');identity=x.get('identity');saved=x.get('saved')
                if not gid or not isinstance(payload,str) or len(payload.encode())>4*1024**2 or not isinstance(identity,str) or len(identity)>100000 or type(saved) is not int:restored['skipped']+=1;continue
                try:
                    scores=json.loads(payload);game=parser.read_game(io.StringIO(prepared[x['digest']][-1]))
                    if len(scores)!=1+sum(1 for _ in game.mainline_moves()):raise ValueError('Tamanho incompatível')
                    validate_catalogue_scores(scores)
                except (ValueError,TypeError,KeyError,AttributeError):restored['skipped']+=1;continue
                before=c.total_changes;c.execute('INSERT OR IGNORE INTO catalogue_analyses VALUES(?,?,?,?)',(gid,identity,payload,saved));n=c.total_changes-before;restored['analyses']+=n;restored['skipped']+=1-n
            for x in d.get('review_notes',[]):
                try:
                    doc,slot,title,label,text=review_note_values(x)
                    rev,updated=x.get('revision'),x.get('updated')
                    if type(rev) is not int or not 1<=rev<2**53-1 or type(updated) is not int or updated<0:raise ValueError('Revisão inválida')
                except (ValueError,TypeError):restored['skipped']+=1;continue
                n=c.execute('INSERT OR IGNORE INTO review_notes VALUES(?,?,?,?,?,?,?)',(doc,slot,title,label,text,rev,updated)).rowcount
                restored['review_notes']+=n;restored['skipped']+=1-n
    CAT_WAKE.set()
    return restored


def catalogue_backup_loop():
    while True:
        try:
            # Create initial backup and refresh the daily snapshot periodically.
            catalogue_backup(False)
        except Exception as exc:print('Backup de estudos:',exc,flush=True)
        time.sleep(3600)


class Handler(BaseHTTPRequestHandler):
    def reply(self,obj,code=200):
        data=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(code); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cross-Origin-Resource-Policy','same-origin'); self.send_header('Referrer-Policy','no-referrer'); self.end_headers(); self.wfile.write(data)
    def send_pgn(self,out,size,filename):
        self.send_response(200)
        self.send_header('Content-Type','application/x-chess-pgn; charset=utf-8')
        self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.send_header('Content-Length',str(size))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.end_headers()
        try:shutil.copyfileobj(out,self.wfile,1024*1024)
        except (BrokenPipeError,ConnectionResetError):pass

    def export_pgn(self,q):
        import tempfile
        with tempfile.TemporaryFile(dir=DATA) as out:
            result=library_query(q,export=out)
            if not result['count']:return self.reply({'error':'Nenhuma partida neste intervalo'},400)
            out.seek(0)
            return self.send_pgn(out,result['bytes'],'caissa-partidas-filtradas.pgn')

    def export_game_pgn(self,id):
        game=library_game(id)
        data=(game['pgn'].rstrip()+'\n').encode('utf-8')
        return self.send_pgn(io.BytesIO(data),len(data),f"caissa-partida-{game['id']}.pgn")

    def valid_host(self):
        return self.headers.get('Host','') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def do_GET(self):
        if not self.valid_host() or self.headers.get('Sec-Fetch-Site')=='cross-site' or self.headers.get('Origin') not in (None,f'http://{self.headers.get("Host")}'): return self.send_error(403)
        u=urlparse(self.path)
        try:
            if u.path=='/api/status': return self.reply(status())
            if u.path=='/api/syzygy/status':return self.reply(tb_status())
            if u.path=='/api/analyze/progress':return self.reply(engine.progress_read(parse_qs(u.query).get('id',[''])[0]))
            if u.path=='/api/profile': return self.reply(profile_read())
            if u.path=='/api/review/notes':return self.reply(review_notes_read(parse_qs(u.query)))
            if u.path=='/api/broadcast/study':return self.reply(official_study_read(parse_qs(u.query).get('id',['0'])[0]))
            if u.path=='/api/broadcast/events':return self.reply(live_events())
            if u.path=='/api/broadcast/live':return self.reply(live_round(parse_qs(u.query).get('id',[''])[0]))
            if u.path=='/api/broadcast/available':return self.reply(broadcast_available())
            if u.path=='/api/broadcast/lumbra/status':return self.reply(lumbra_status())
            if u.path=='/api/broadcast/historic/status':return self.reply(historic_status())
            if u.path=='/api/catalogue/checkpoint':return self.reply(catalogue_checkpoint_read(parse_qs(u.query).get('id',['0'])[0]))
            if u.path=='/api/catalogue/analysis':return self.reply(catalogue_analysis_read(parse_qs(u.query).get('id',['0'])[0]))
            if u.path=='/api/catalogue/coverage':return self.reply(catalogue_coverage())
            if u.path=='/api/catalogue/exercises':return self.reply(catalogue_exercises())
            if u.path=='/api/library/disk':return self.reply(library_disk_status())
            if u.path=='/api/catalogue/backups':return self.reply(catalogue_backups_list())
            if u.path=='/api/catalogue/status':return self.reply(catalogue_status())
            if u.path=='/api/catalogue/collections':return self.reply(catalogue_collections())
            if u.path=='/api/catalogue/player':return self.reply(catalogue_player(parse_qs(u.query)))
            if u.path=='/api/catalogue/news':return self.reply(catalogue_watch_news())
            if u.path=='/api/catalogue/duplicate-group':return self.reply(catalogue_duplicate_group(parse_qs(u.query)))
            if u.path=='/api/catalogue/possible-duplicates':return self.reply(catalogue_possible_duplicates())
            if u.path=='/api/catalogue/duplicates':return self.reply(catalogue_duplicates())
            if u.path=='/api/broadcast/recent/status':return self.reply(recent_status())
            if u.path=='/api/broadcast/startup':
                from launcher import startup_shortcut
                return self.reply(startup_shortcut())
            if u.path=='/api/downloads/status':return self.reply(downloads_snapshot())
            if u.path=='/api/broadcast/status':return self.reply(broadcast_status())
            if u.path=='/api/library/fide-profile':return self.reply(fide_registry_profile(parse_qs(u.query).get('id',[''])[0]))
            if u.path=='/api/library/fide':return self.reply(library_fide_players(parse_qs(u.query)))
            if u.path=='/api/library/players':return self.reply(library_players(parse_qs(u.query)))
            if u.path=='/api/library/events':return self.reply(library_events(parse_qs(u.query)))
            if u.path=='/api/library/export':return self.export_pgn(parse_qs(u.query))
            if u.path=='/api/library/games':return self.reply(library_query(parse_qs(u.query)))
            if u.path=='/api/library/game.pgn':return self.export_game_pgn(parse_qs(u.query).get('id',['0'])[0])
            if u.path=='/api/library/game':return self.reply(library_game(parse_qs(u.query).get('id',['0'])[0]))
            if u.path=='/api/diagnostics':return self.reply(diagnostics())
            if u.path=='/api/profile/backups': return self.reply(profile_backups())
            if u.path=='/api/profile/backup': return self.reply(profile_backup_read(parse_qs(u.query).get('date',[''])[0]))
            if u.path=='/favicon.ico':
                from launcher import icon_file
                data=icon_file().read_bytes();self.send_response(200);self.send_header('Content-Type','image/x-icon');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            if u.path=='/api/update/check': return self.reply(updates.manifest())
            if u.path=='/api/puzzles': return self.reply(query(parse_qs(u.query)))
            if u.path in ('/api/chesscom/archives','/api/chesscom/games'):
                q=parse_qs(u.query);name=q.get('username',[''])[0]
                return self.reply(chess_archives(name) if u.path.endswith('/archives') else chess_games(name,q.get('month',[''])[0]))
            files={'/':('index.html','text/html'),'/chess.js':('chess.js','text/javascript'),'/app.js':('app.js','text/javascript'),'/training.js':('training.js','text/javascript'),'/style.css':('style.css','text/css')}
            if u.path not in files: return self.send_error(404)
            name,ct=files[u.path]; data=(ROOT/name).read_bytes()
            if name=='index.html':
                installed=updates.version(); updates.ver(installed)
                data=data.replace(b'__CAISSA_VERSION__',installed.encode('ascii'))
            self.send_response(200); self.send_header('Content-Type',ct+'; charset=utf-8');self.send_header('Content-Length',str(len(data))); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cache-Control','no-cache'); self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"); self.end_headers();self.wfile.write(data)
        except Exception as e: self.reply({'error':str(e)},400)
    def do_POST(self):
        # Reject cross-origin mutations. Limit request size before reading.
        if not self.valid_host() or self.headers.get('Sec-Fetch-Site')=='cross-site' or self.headers.get('Origin') not in (None,f'http://{self.headers.get("Host")}'): return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<=size<=updates.MAX: return self.send_error(413)
            if self.headers.get('Transfer-Encoding'):return self.send_error(400)
            if self.path in ('/api/study/masters','/api/study/tablebase','/api/analyze','/api/analyze/batch','/api/analyze/cancel','/api/update/config') and self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(415)
            if self.path=='/api/profile/restore-backup':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(repair_profile(json.loads(self.rfile.read(size))))
            if urlparse(self.path).path=='/api/broadcast/lumbra/chunk':
                if not 0<size<=LUMBRA_CHUNK or self.headers.get('Content-Type','').split(';')[0]!='application/octet-stream':return self.send_error(400)
                q=parse_qs(urlparse(self.path).query)
                block=self.rfile.read(size)
                if len(block)!=size:return self.send_error(400)
                return self.reply(lumbra_chunk(self.headers.get('X-Caissa-Import',''),int(q.get('offset',['-1'])[0]),block))
            if self.path=='/api/broadcast/lumbra/local':
                if size>8192 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(lumbra_local_start(json.loads(self.rfile.read(size))))
            if self.path in ('/api/broadcast/lumbra/start','/api/broadcast/lumbra/finish','/api/broadcast/lumbra/pause'):
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size))
                if self.path.endswith('/start'):return self.reply(lumbra_begin(d))
                if self.path.endswith('/finish'):return self.reply(lumbra_finish(d))
                return self.reply(lumbra_pause())
            if self.path in ('/api/broadcast/historic/start','/api/broadcast/historic/pause','/api/broadcast/historic/pack'):
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                self.rfile.read(size)
                return self.reply(historic_pause() if self.path.endswith('/pause') else historic_start(self.path.endswith('/pack')))
            if self.path in ('/api/broadcast/history','/api/broadcast/positions'):
                if size>9*1024*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size));return self.reply(history_import(d) if self.path.endswith('/history') else library_positions(d))
            if self.path=='/api/review/notes':
                if size>1024*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(review_note_write(json.loads(self.rfile.read(size))))
            if self.path=='/api/broadcast/study':
                if size>1024*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(official_study_write(json.loads(self.rfile.read(size))))
            if self.path=='/api/library/storage-config':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(library_storage_config(json.loads(self.rfile.read(size))))
            if self.path=='/api/library/audit':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                self.rfile.read(size);return self.reply(library_audit_start())
            if self.path=='/api/library/move':
                if size>8192 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(library_move_request(json.loads(self.rfile.read(size))))
            if self.path=='/api/library/external-backup':
                if size>8192 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(external_backup_start(json.loads(self.rfile.read(size))))
            if self.path=='/api/catalogue/restore':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(catalogue_restore(json.loads(self.rfile.read(size))))
            if self.path=='/api/catalogue/checkpoint':
                if size>5*1024**2 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(catalogue_checkpoint_save(json.loads(self.rfile.read(size))))
            if self.path=='/api/catalogue/analysis':
                if size>5*1024**2 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(catalogue_analysis_save(json.loads(self.rfile.read(size))))
            if self.path in ('/api/catalogue/config','/api/catalogue/collection','/api/catalogue/explorer','/api/catalogue/watch','/api/catalogue/backup'):
                if size>8192 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size))
                if self.path.endswith('/config'):return self.reply(catalogue_config(d))
                if self.path.endswith('/collection'):return self.reply(catalogue_collection(d))
                if self.path.endswith('/explorer'):return self.reply(catalogue_explorer(d))
                if self.path.endswith('/watch'):return self.reply(catalogue_watch(d))
                return self.reply(catalogue_backup(d.get('full') is True))
            if self.path=='/api/broadcast/startup':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size))
                if type(d.get('enabled')) is not bool:raise ValueError('Configuração inválida')
                from launcher import startup_shortcut
                return self.reply(startup_shortcut(d['enabled']))
            if self.path=='/api/broadcast/recent/config':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(recent_config(json.loads(self.rfile.read(size))))
            if self.path=='/api/broadcast/save-game':
                if size>256*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(save_remote_game(json.loads(self.rfile.read(size))))
            if self.path=='/api/broadcast/queue':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(broadcast_queue_config(json.loads(self.rfile.read(size))))
            if self.path=='/api/broadcast/manual':
                if size>32768 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                return self.reply(broadcast_manual(json.loads(self.rfile.read(size))))
            if self.path=='/api/broadcast/config':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size));return self.reply(broadcast_config(d.get('enabled')))
            if self.path=='/api/library/import':
                if size>8*1024*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(415 if size<=8*1024*1024 else 413)
                return self.reply(library_insert(json.loads(self.rfile.read(size))))
            if self.path=='/api/profile':
                if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.send_error(415)
                data=profile_write(json.loads(self.rfile.read(size)))
                return self.reply(data,409 if data.get('conflict') else 200)
            if self.path=='/api/update/local':
                if self.headers.get('Content-Type','').split(';')[0]!='application/zip':return self.send_error(415)
                return self.reply(updates.stage(self.rfile.read(size)))
            if self.path=='/api/update/download': return self.reply(updates.download())
            if self.path=='/api/update/restart': return self.reply(request_restart())
            if self.path=='/api/engine/install': return self.reply(engine.start_install())
            if self.path in ('/api/study/masters','/api/study/tablebase'):
                if size>2048: return self.send_error(413)
                d=json.loads(self.rfile.read(size))
                return self.reply(study_masters(d['fen'],d.get('token')) if self.path.endswith('/masters') else study_tablebase_auto(d['fen']) if d.get('auto') is True else study_tablebase(d['fen'],d.get('online') is True))
            if self.path in ('/api/syzygy/install','/api/syzygy/cancel'):
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size));return self.reply(tb_start(d.get('pieces',5)) if self.path.endswith('/install') else tb_cancel())
            if self.path=='/api/analyze/compare':
                if size>2048 or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_error(400)
                d=json.loads(self.rfile.read(size));return self.reply(engine.compare_uci(d['fen'],d.get('depth',16)))
            if self.path=='/api/analyze/cancel':
                if size>2048:return self.send_error(413)
                d=json.loads(self.rfile.read(size));return self.reply(engine.cancel_search(d['request_id']))
            if self.path=='/api/analyze/batch':
                if size>8192: return self.send_error(413)
                d=json.loads(self.rfile.read(size))
                return self.reply({'results':cached_review_batch(d['fens'],d.get('depth',14),d.get('multipv',3),d.get('threads'),d.get('hash_mb'),d.get('request_id'))})
            if self.path in ('/api/update/config','/api/analyze'):
                if size>8192: return self.send_error(413)
                d=json.loads(self.rfile.read(size))
                if self.path=='/api/update/config': updates.save_config(d.get('url',''));return self.reply({'ok':True})
                return self.reply(engine.analyze(d['fen'],d.get('depth',16),d.get('multipv',3),d.get('skill',20),d.get('request_id'),d.get('live') is True,d.get('continuous') is True,d.get('threads'),d.get('hash_mb')))
            if self.path!='/api/import': return self.send_error(404)
        except Exception as e: return self.reply({'error':str(e)},400)
        if not start_import(): return self.reply({'error':'Importação em andamento'},409)
        self.reply({'ok':True})

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--import-file',type=Path); parser.add_argument('--import-historic',type=Path); parser.add_argument('--import-fide-xml',type=Path); parser.add_argument('--fide-month'); parser.add_argument('--lumbra-noncommercial',action='store_true',help='Acervo Lumbra CC BY-NC 4.0, uso não comercial'); parser.add_argument('--port',type=int,default=8765);parser.add_argument('--no-browser',action='store_true'); parser.add_argument('--no-auto-import',action='store_true',help='Não baixar a base automaticamente'); parser.add_argument('--managed',action='store_true',help='Inicialização controlada pelo launcher'); parser.add_argument('--prepare-library',action='store_true'); opts=parser.parse_args()
    AUTO_RESTART=opts.managed and os.environ.get('CAISSA_AUTO_RESTART')=='1'
    if opts.port==8765:
        use_permanent_library();load_library_location()
    if opts.prepare_library:
        if opts.port!=8765:raise ValueError('Use a porta normal do CAISSA para manutenção')
        with ThreadingHTTPServer(('127.0.0.1',opts.port),Handler):
            result=apply_library_move();print(result)
        sys.exit(1 if result.get('phase')=='error' else 0)
    if opts.import_fide_xml:
        print(fide_registry_import(opts.import_fide_xml,opts.fide_month),'registros FIDE importados');sys.exit(0)
    if opts.import_historic:
        added,rejected=historic_local_import(opts.import_historic,opts.lumbra_noncommercial)
        print(f'{added} adicionadas, {rejected} ignoradas');sys.exit(0)
    if (DATA/'syzygy').is_dir():engine.configure_tablebases(DATA/'syzygy')
    if not DB.exists(): build(ROOT/'demo.csv',DB)
    if opts.import_file:
        import_job(opts.import_file); print(job); sys.exit(0 if job['phase']=='done' else 1)
    server=ThreadingHTTPServer(('127.0.0.1',opts.port),Handler); url=f'http://127.0.0.1:{opts.port}/'; print('CAISSA:',url,'— mantenha esta janela aberta.')
    if not opts.no_auto_import and (opts.managed or not opts.no_browser):
        start_import(automatic=True)
        threading.Thread(target=broadcast_loop,name='CAISSA-Broadcast-Sync',daemon=True).start()
        threading.Thread(target=recent_loop,name='CAISSA-Recent-Games',daemon=True).start()
        threading.Thread(target=discovery_loop,name='CAISSA-Discovery',daemon=True).start()
        threading.Thread(target=catalogue_loop,name='CAISSA-Catalogue',daemon=True).start()
        threading.Thread(target=catalogue_backup_loop,name='CAISSA-Study-Backup',daemon=True).start()
    if opts.port==8765 or opts.managed or not opts.no_browser: engine.start_install()
    if not opts.no_browser:
        threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
