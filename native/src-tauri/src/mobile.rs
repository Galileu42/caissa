//! Android data services: no localhost server, no external executable.
use serde_json::{json, Value};
use std::{collections::{BTreeMap,BTreeSet},fs::{self,File},io::{Read,Write,BufReader},path::{Path,PathBuf},sync::{Mutex,OnceLock,atomic::{AtomicBool,Ordering}},time::Duration};
use rusqlite::{Connection,params,params_from_iter,types::Value as Sql};
use sha2::{Digest,Sha256};
use shakmaty::{fen::Fen,Chess,CastlingMode,Position};
use shakmaty_syzygy::{Tablebase,AmbiguousWdl};
#[cfg(target_os="android")]
use tauri::Manager;
type R<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
static DB_JOB: OnceLock<Mutex<Value>>=OnceLock::new();
static TB_JOB: OnceLock<Mutex<Value>>=OnceLock::new();
static TB_STOP:AtomicBool=AtomicBool::new(false);
const BASE:&str="https://tablebase.lichess.ovh/tables/standard/";
fn job(slot:&OnceLock<Mutex<Value>>)->&Mutex<Value>{slot.get_or_init(||Mutex::new(json!({"phase":"idle","message":"Disponível sob demanda","rows":0,"files":0,"total":0,"bytes":0})))}
fn set(slot:&OnceLock<Mutex<Value>>,v:Value){*job(slot).lock().unwrap()=v;}
fn snap(slot:&OnceLock<Mutex<Value>>)->Value{job(slot).lock().unwrap().clone()}
fn active(v:&Value)->bool{matches!(v["phase"].as_str(),Some("starting"|"manifest"|"download"|"import"|"indexing"|"verify"))}
fn client()->R<reqwest::blocking::Client>{Ok(reqwest::blocking::Client::builder().connect_timeout(Duration::from_secs(30)).timeout(Duration::from_secs(7200)).redirect(reqwest::redirect::Policy::custom(|a|{if a.url().scheme()=="https"&&a.previous().len()<5{a.follow()}else{a.stop()}})).user_agent("Caissa Android/2.0").build()?)}
#[cfg(target_os="android")]
fn data(app:&tauri::AppHandle)->R<PathBuf>{let p=app.path().app_data_dir()?.join("library");fs::create_dir_all(&p)?;Ok(p)}
fn size(p:&Path)->u64{p.metadata().map(|m|m.len()).unwrap_or(0)}
fn free(p:&Path)->u64{fs2::available_space(p).unwrap_or(0)}
fn db(p:&Path)->PathBuf{p.join("puzzles.sqlite")}
fn open(p:&Path)->R<Connection>{let c=Connection::open_with_flags(db(p),rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;c.busy_timeout(Duration::from_secs(5))?;Ok(c)}
fn count(c:&Connection)->R<u64>{Ok(c.query_row("SELECT count FROM meta",[],|r|r.get(0))?)}
fn db_status(p:&Path)->R<Value>{
 let mut d=json!({"job":snap(&DB_JOB),"demo":true,"storage":{"puzzles":size(&db(p)),"profile":size(&p.join("user.sqlite")),"free":free(p)},"data_path":"Biblioteca privada do Caissa no tablet"});
 if db(p).is_file(){let c=open(p)?;let mut s=c.prepare("SELECT tag,count FROM theme_counts ORDER BY tag")?;let rows=s.query_map([],|r|Ok(json!({"tag":r.get::<_,String>(0)?,"count":r.get::<_,u64>(1)?})))?.collect::<Result<Vec<_>,_>>()?;d["count"]=json!(count(&c)?);d["themes"]=json!(rows);d["demo"]=json!(false);d["source"]=json!("Lichess Open Database · offline");}
 Ok(d)
}
fn extra_tags(fen:&str,moves:&str,tags:&str)->String{
 let mut result:BTreeSet<&str>=tags.split_whitespace().collect();
 let squares:Vec<char>=fen.split_whitespace().next().unwrap_or("").chars().flat_map(|x|if let Some(n)=x.to_digit(10){vec!['.';n as usize]}else if x=='/'{vec![]}else{vec![x]}).collect();
 if let Some(m)=moves.split_whitespace().nth(1){let b=m.as_bytes();if b.len()>=2&&(b'a'..=b'h').contains(&b[0])&&(b'1'..=b'8').contains(&b[1]){let i=((b'8'-b[1]) as usize)*8+(b[0]-b'a') as usize;if matches!(squares.get(i),Some('n'|'N')){result.insert("knightMove");}}}
 result.into_iter().collect::<Vec<_>>().join(" ")
}
fn build_db<Rd:Read>(reader:Rd,tmp:&Path)->R<u64>{
 let mut c=Connection::open(tmp)?;
 c.execute_batch("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=FILE; PRAGMA cache_size=-32768; CREATE TABLE puzzles(id TEXT PRIMARY KEY,fen TEXT NOT NULL,moves TEXT NOT NULL,rating INTEGER NOT NULL,popularity INTEGER,themes TEXT,game TEXT,openings TEXT);CREATE TABLE tags(tag TEXT NOT NULL,rating INTEGER NOT NULL,id TEXT NOT NULL);CREATE TABLE meta(count INTEGER NOT NULL);")?;
 let mut csv=csv::Reader::from_reader(reader);
 let h=csv.headers()?.clone();
 let col=|name:&str|h.iter().position(|x|x==name).ok_or_else(||format!("Campo CSV ausente: {name}"));
 let (id,fen,moves,rating,pop,tags,game,openings)=(col("PuzzleId")?,col("FEN")?,col("Moves")?,col("Rating")?,col("Popularity")?,col("Themes")?,col("GameUrl")?,col("OpeningTags")?);
 let mut n=0u64;
 let tx=c.transaction()?;
 {let mut p=tx.prepare_cached("INSERT INTO puzzles VALUES(?,?,?,?,?,?,?,?)")?;let mut t=tx.prepare_cached("INSERT INTO tags VALUES(?,?,?)")?;
 for record in csv.records(){let r=record?;let a=&r[id];let f=&r[fen];let m=&r[moves];let rating:i64=r[rating].parse()?;let pop:i64=r[pop].parse()?;let tags=extra_tags(f,m,&r[tags]);if a.len()>64||f.len()>160||m.len()>256||!(0..=4000).contains(&rating){return Err("Registro inválido na base oficial".into())}p.execute(params![a,f,m,rating,pop,tags,&r[game],&r[openings]])?;for tag in tags.split_whitespace(){t.execute(params![tag,rating,a])?;}n+=1;
 if n%20000==0{set(&DB_JOB,json!({"phase":"import","rows":n,"message":format!("{n} exercícios importados. Mantenha o app aberto.")}));}
 }}
 if n==0{return Err("Base vazia".into())}
 tx.execute("INSERT INTO meta VALUES(?)",[n])?;tx.commit()?;
 set(&DB_JOB,json!({"phase":"indexing","rows":n,"message":"Preparando filtros por tema e rating…"}));
 c.execute_batch("CREATE INDEX puzzle_rating ON puzzles(rating,id);CREATE INDEX tag_rating ON tags(tag,rating,id);CREATE TABLE theme_counts AS SELECT tag,count(*) AS count FROM tags GROUP BY tag;")?;
 set(&DB_JOB,json!({"phase":"verify","rows":n,"message":"Verificando integridade…"}));
 if c.query_row("PRAGMA quick_check",[],|r|r.get::<_,String>(0))?!="ok"{return Err("Banco incompleto ou corrompido".into())}
 c.close().map_err(|(_,e)|e)?;Ok(n)
}
fn import_db(p:&Path)->R<u64>{
 if free(p)<15*1024*1024*1024{return Err("Reserve pelo menos 15 GB livres para o banco e seus índices.".into())}
 let temp=p.join("puzzles.import");let _=fs::remove_file(&temp);
 let result=(||->R<u64>{set(&DB_JOB,json!({"phase":"download","rows":0,"message":"Conectando à base oficial Lichess…"}));
 let resp=client()?.get("https://database.lichess.org/lichess_db_puzzle.csv.zst").send()?.error_for_status()?;
 if resp.url().scheme()!="https"{return Err("Origem de download insegura".into())}
 let decoder=zstd::stream::read::Decoder::new(BufReader::new(resp))?;
 let n=build_db(decoder,&temp)?;
 if n<100000{return Err("Download oficial incompleto".into())}
 fs::rename(&temp,db(p))?;Ok(n)})();
 let _=fs::remove_file(&temp);result
}
fn start_db(p:PathBuf)->Value{
 {let mut j=job(&DB_JOB).lock().unwrap();if active(&j){return j.clone()}*j=json!({"phase":"starting","rows":0,"message":"Preparando base…"});}
 std::thread::spawn(move||match import_db(&p){Ok(n)=>set(&DB_JOB,json!({"phase":"done","rows":n,"message":"Base instalada e verificada. Disponível offline."})),Err(e)=>set(&DB_JOB,json!({"phase":"error","message":e.to_string()}))});json!({"ok":true})
}
fn query(p:&Path,raw:&str)->R<Value>{
 let c=open(p)?;let u=reqwest::Url::parse(&format!("https://caissa.invalid/{raw}"))?;
 let get=|key:&str|u.query_pairs().find(|(k,_)|k==key).map(|(_,v)|v.into_owned()).unwrap_or_default();
 let int=|key:&str,default:i64| get(key).parse::<i64>().unwrap_or(default);
 let (lo,hi,n,pop)=(int("min",0).max(0),int("max",3500).min(4000),int("n",20).clamp(1,200),int("pop",-100));
 if lo>hi{return Err("Rating mínimo maior que máximo".into())}
 let tags:BTreeSet<String>=u.query_pairs().filter(|(k,_)|k=="theme").map(|(_,v)|v.into_owned()).take(30).collect();
 let excludes:BTreeSet<String>=u.query_pairs().filter(|(k,_)|k=="exclude").map(|(_,v)|v.into_owned()).take(200).collect();
 let mut a:Vec<Sql>=vec![lo.into(),hi.into()];
 let mut q=String::from("SELECT p.* FROM puzzles p WHERE p.rating BETWEEN ? AND ?");
 if !tags.is_empty(){let marks=vec!["?";tags.len()].join(",");q+=&format!(" AND p.id IN (SELECT id FROM tags WHERE tag IN ({marks}) AND rating BETWEEN ? AND ? GROUP BY id");a.extend(tags.iter().cloned().map(Sql::Text));a.push(lo.into());a.push(hi.into());if get("mode")=="all"{q+=" HAVING count(*)=?";a.push((tags.len() as i64).into())}q+=")";}
 if pop>-100{q+=" AND p.popularity>=?";a.push(pop.into());}
 if !excludes.is_empty(){q+=&format!(" AND p.id NOT IN ({})",vec!["?";excludes.len()].join(","));a.extend(excludes.into_iter().map(Sql::Text));}
 let order=get("order");let after=get("afterId");let before=get("beforeId");
 if !after.is_empty()&&order=="streamRating"{q+=" AND (p.rating,p.id)>(?,?)";a.push(int("afterRating",0).into());a.push(after.into());}
 else if !after.is_empty()&&order=="stream"{q+=" AND p.id>?";a.push(after.into());}
 if !before.is_empty()&&order=="stream"{q+=" AND p.id<=?";a.push(before.into());}
 q+=match order.as_str(){"streamRating"=>" ORDER BY p.rating,p.id","stream"=>" ORDER BY p.id","asc"=>" ORDER BY p.rating,random() ",_=>" ORDER BY random()"};
 q+=" LIMIT ?";a.push(n.into());
 let mut stmt=c.prepare(&q)?;let rows=stmt.query_map(params_from_iter(a),|r|Ok(json!({"id":r.get::<_,String>(0)?,"fen":r.get::<_,String>(1)?,"moves":r.get::<_,String>(2)?,"rating":r.get::<_,i64>(3)?,"popularity":r.get::<_,i64>(4)?,"themes":r.get::<_,String>(5)?,"game":r.get::<_,String>(6)?,"openings":r.get::<_,String>(7)?})))?.collect::<Result<Vec<_>,_>>()?;
 Ok(json!(rows))
}
fn tb_dir(p:&Path)->PathBuf{p.join("syzygy")}
fn tb_status(p:&Path)->Value{
 let mut d=snap(&TB_JOB);let dir=tb_dir(p);let mut files=0;let mut bytes=0;
 if let Ok(rows)=fs::read_dir(&dir){for entry in rows.flatten(){let p=entry.path();if matches!(p.extension().and_then(|x|x.to_str()),Some("rtbw"|"rtbz")){files+=1;bytes+=size(&p)}}}
 let verified=fs::read(dir.join("verified.json")).ok().and_then(|b|serde_json::from_slice::<Value>(&b).ok());
 let complete=verified.as_ref().filter(|m|m["files"].as_array().is_some_and(|files|!files.is_empty()&&files.iter().all(|x|x.as_str().is_some_and(|n|dir.join(n).is_file())))).and_then(|m|m["pieces"].as_u64()).unwrap_or(0);
 d["installed_files"]=json!(files);d["installed_bytes"]=json!(bytes);d["complete_pieces"]=json!(complete);d["reader_ready"]=json!(true);d["free"]=json!(free(p));d["directory"]=json!("Finais offline · biblioteca privada");d
}
fn hash(p:&Path)->R<String>{let mut f=File::open(p)?;let mut h=Sha256::new();let mut buf=[0;65536];loop{let n=f.read(&mut buf)?;if n==0{break}h.update(&buf[..n]);}Ok(format!("{:x}",h.finalize()))}
fn manifest(raw:&str,pieces:u64)->R<BTreeMap<String,String>>{
 let mut entries=BTreeMap::new();for l in raw.lines(){let mut w=l.split_whitespace();let Some(h)=w.next()else{continue};let Some(path)=w.next()else{continue};let name=path.trim_start_matches('*').rsplit('/').next().unwrap_or("");
 let Some((material,ext))=name.split_once('.')else{continue};let Some((a,b))=material.split_once('v')else{continue};
 let valid=|s:&str|s.starts_with('K')&&s.len()<=4&&s[1..].bytes().all(|b|b"QRBNP".contains(&b));
 if h.len()==64&&h.bytes().all(|b|b.is_ascii_hexdigit())&&matches!(ext,"rtbw"|"rtbz")&&valid(a)&&valid(b)&&(a.len()+b.len())<=pieces as usize{entries.insert(name.to_string(),h.to_ascii_lowercase());}}
 let expected=match pieces{3=>10,4=>70,5=>290,_=>return Err("Escolha 3, 4 ou 5 peças".into())};
 if entries.len()!=expected{return Err(format!("Manifesto incompleto: {}/{}",entries.len(),expected).into())}Ok(entries)
}
fn download_tb(p:&Path,pieces:u64)->R<()>{
 let dir=tb_dir(p);fs::create_dir_all(&dir)?;if free(p)<(match pieces{3=>20,4=>100,5=>1200,_=>return Err("Conjunto inválido".into())})*1024*1024{return Err("Espaço livre insuficiente".into())}
 let cli=client()?;set(&TB_JOB,json!({"phase":"manifest","message":"Consultando manifesto SHA-256","files":0,"total":0}));
 let mut raw=String::new();cli.get(format!("{BASE}sha256")).send()?.error_for_status()?.take(8*1024*1024).read_to_string(&mut raw)?;
 let entries=manifest(&raw,pieces)?;let total=entries.len();
 for(i,(name,digest))in entries.iter().enumerate(){
 if TB_STOP.load(Ordering::Relaxed){return Err("Instalação pausada".into())}
 let dest=dir.join(name);set(&TB_JOB,json!({"phase":"download","message":format!("Verificando {name}"),"files":i,"total":total}));
 if dest.is_file()&&hash(&dest)?==*digest{continue}
 let tmp=dir.join(format!("{name}.part"));let r=(||->R<()>{let folder=if name.ends_with(".rtbw"){"3-4-5-wdl"}else{"3-4-5-dtz"};let mut resp=cli.get(format!("{BASE}{folder}/{name}")).send()?.error_for_status()?;let mut f=File::create(&tmp)?;let mut h=Sha256::new();let mut buf=[0;65536];let mut bytes=0u64;
 loop{if TB_STOP.load(Ordering::Relaxed){return Err("Instalação pausada".into())}let n=resp.read(&mut buf)?;if n==0{break}bytes+=n as u64;if bytes>1024*1024*1024{return Err("Tabela excede limite".into())}h.update(&buf[..n]);f.write_all(&buf[..n])?;}f.sync_all()?;if format!("{:x}",h.finalize())!=*digest{return Err(format!("SHA-256 inválido: {name}").into())}fs::rename(&tmp,&dest)?;Ok(())})();let _=fs::remove_file(tmp);r?;
 }
 if tb_status(p)["complete_pieces"].as_u64().unwrap_or(0)<=pieces{let tmp=dir.join("verified.tmp");fs::write(&tmp,serde_json::to_vec(&json!({"pieces":pieces,"files":entries.keys().collect::<Vec<_>>()}))?)?;fs::rename(tmp,dir.join("verified.json"))?;}
 Ok(())
}
fn start_tb(p:PathBuf,pieces:u64)->R<Value>{
 if !matches!(pieces,3|4|5){return Err("Conjunto inválido".into())}
 {let mut j=job(&TB_JOB).lock().unwrap();if active(&j){return Ok(j.clone())}TB_STOP.store(false,Ordering::Relaxed);*j=json!({"phase":"starting","message":"Preparando tabelas","files":0,"total":0});}
 std::thread::spawn(move||match download_tb(&p,pieces){Ok(())=>set(&TB_JOB,json!({"phase":"done","message":"Tabelas verificadas. Consulta offline disponível."})),Err(e)=>set(&TB_JOB,json!({"phase":if TB_STOP.load(Ordering::Relaxed){"paused"}else{"error"},"message":e.to_string()}))});Ok(json!({"ok":true}))
}
fn probe(tb:&Tablebase<Chess>,pos:&Chess)->R<(&'static str,Option<i32>)>{
 if pos.is_checkmate(){return Ok(("loss",Some(0)))}if pos.is_stalemate()||pos.is_insufficient_material(){return Ok(("draw",Some(0)))}
 let category=match tb.probe_wdl(pos)?{AmbiguousWdl::Win=>"win",AmbiguousWdl::Loss=>"loss",AmbiguousWdl::Draw=>"draw",AmbiguousWdl::CursedWin=>"cursed-win",AmbiguousWdl::BlessedLoss=>"blessed-loss",AmbiguousWdl::MaybeWin=>"maybe-win",AmbiguousWdl::MaybeLoss=>"maybe-loss"};
 let dtz=tb.probe_dtz(pos).ok().map(|d|d.ignore_rounding().0);Ok((category,dtz))
}
fn tablebase(p:&Path,body:&Value)->R<Value>{
 let fen=body["fen"].as_str().ok_or("FEN ausente")?;if fen.len()>160{return Err("FEN inválida".into())}
 let pos:Chess=fen.parse::<Fen>()?.into_position(CastlingMode::Standard)?;
 if fen.split_whitespace().nth(2)!=Some("-")||pos.board().occupied().count()>7{return Err("Syzygy exige até sete peças e nenhum direito de roque".into())}
 if body["online"]==true{
 let d:Value=client()?.get("https://tablebase.lichess.ovh/standard").query(&[("fen",fen)]).send()?.error_for_status()?.json()?;
 return Ok(json!({"source":"Lichess Syzygy online","category":d["category"],"dtz":d["dtz"],"moves":d["moves"]}))
 }
 let mut tb=Tablebase::<Chess>::new();tb.add_directory(tb_dir(p)).map_err(|_|"Instale as tabelas em Configurações → Banco de exercícios → Finais offline")?;
 let (category,dtz)=probe(&tb,&pos).map_err(|_|"Tabela necessária não instalada ou posição não suportada")?;
 let mut rows=vec![];for m in pos.legal_moves(){let uci=shakmaty::uci::UciMove::from_move(m,CastlingMode::Standard).to_string();let next=pos.clone().play(m)?;let(c,d)=probe(&tb,&next).unwrap_or(("unknown",None));rows.push(json!({"uci":uci,"category":c,"dtz":d}));}
 Ok(json!({"source":"Syzygy local","category":category,"dtz":dtz,"moves":rows}))
}

// Native user data: transactional profile, snapshots, PGN and persistent analysis cache.
fn user_db(p:&Path)->R<Connection>{
 let c=Connection::open(p.join("user.sqlite"))?;c.busy_timeout(Duration::from_secs(15))?;
 c.execute_batch("PRAGMA journal_mode=WAL;PRAGMA synchronous=FULL;
 CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,payload TEXT NOT NULL,previous TEXT);
 CREATE TABLE IF NOT EXISTS backups(day TEXT PRIMARY KEY,payload TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS quarantine(id INTEGER PRIMARY KEY,payload TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY,digest TEXT UNIQUE NOT NULL,folder TEXT NOT NULL,white TEXT NOT NULL,black TEXT NOT NULL,event TEXT NOT NULL,date TEXT NOT NULL,result TEXT NOT NULL,pgn TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS games_folder ON games(folder,id);
 CREATE TABLE IF NOT EXISTS evaluations(k TEXT PRIMARY KEY,payload TEXT NOT NULL,used INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS migrations(name TEXT PRIMARY KEY);")?;
 Ok(c)
}
fn payload(v:&Value)->R<String>{
 if !v.is_object()||!v["rating"].as_f64().is_some_and(|n|(0.0..=4000.0).contains(&n)){return Err("Rating inválido".into())}
 let hist=v["history"].as_array().ok_or("Histórico inválido")?;
 if hist.len()>100000{return Err("Histórico excede limite".into())}
 for x in hist{let p=&x["puzzle"];if !x["ok"].is_boolean()||!["id","fen","moves","themes"].iter().all(|k|p[*k].is_string())||!p["rating"].is_number(){return Err("Registro inválido no histórico".into())}}
 for k in ["skills","cards","favorites","rushErrors","preferences"]{if v.get(k).is_some()&&!v[k].is_object(){return Err(format!("Perfil inválido: {k}").into())}}
 let raw=serde_json::to_string(v)?;if raw.len()>24*1024*1024{return Err("Perfil excede 24 MiB".into())}Ok(raw)
}
fn valid_state(raw:&str)->Option<Value>{let v:Value=serde_json::from_str(raw).ok()?;payload(&v).ok()?;Some(v)}
fn snapshot(c:&Connection,raw:&str)->R<()>{
 c.execute("INSERT OR IGNORE INTO backups(day,payload) VALUES(date('now'),?)",[raw])?;
 c.execute("DELETE FROM backups WHERE day NOT IN(SELECT day FROM backups ORDER BY day DESC LIMIT 14)",[])?;Ok(())
}
fn profile_read(p:&Path)->R<Value>{
 use rusqlite::OptionalExtension;
 let c=user_db(p)?;let row=c.query_row("SELECT revision,payload,previous FROM profile WHERE id=1",[],|r|Ok((r.get::<_,i64>(0)?,r.get::<_,String>(1)?,r.get::<_,Option<String>>(2)?))).optional()?;
 let Some((rev,raw,previous))=row else{return Ok(json!({"revision":0,"state":null}))};
 if let Some(state)=valid_state(&raw){return Ok(json!({"revision":rev,"state":state}))}
 if let Some(state)=previous.as_deref().and_then(valid_state){return Ok(json!({"revision":rev,"state":state,"recovered":"revisão anterior"}))}
 let mut s=c.prepare("SELECT day,payload FROM backups ORDER BY day DESC")?;let mut rows=s.query([])?;
 while let Some(row)=rows.next()?{let raw:String=row.get(1)?;if let Some(state)=valid_state(&raw){return Ok(json!({"revision":rev,"state":state,"recovered":row.get::<_,String>(0)?}))}}
 Err("Perfil danificado sem cópia recuperável. Preserve os dados.".into())
}
fn profile_write(p:&Path,b:&Value)->R<Value>{
 use rusqlite::OptionalExtension;
 let revision=b["revision"].as_i64().filter(|x|*x>=0).ok_or("Revisão inválida")?;
 let raw=payload(&b["state"])?;let mut c=user_db(p)?;let tx=c.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
 let current=tx.query_row("SELECT revision,payload FROM profile WHERE id=1",[],|r|Ok((r.get::<_,i64>(0)?,r.get::<_,String>(1)?))).optional()?;
 let rev=current.as_ref().map(|x|x.0).unwrap_or(0);
 if rev!=revision{return Ok(json!({"conflict":true,"revision":rev}))}
 let previous=current.as_ref().map(|x|x.1.as_str()).filter(|x|valid_state(x).is_some());
 snapshot(&tx,previous.unwrap_or(&raw))?;
 tx.execute("INSERT OR REPLACE INTO profile VALUES(1,?,?,?)",params![rev+1,raw,previous])?;tx.commit()?;
 Ok(json!({"revision":rev+1,"saved":true,"backup":true}))
}
fn backups(p:&Path)->R<Value>{let c=user_db(p)?;let mut s=c.prepare("SELECT day FROM backups ORDER BY day DESC")?;let dates=s.query_map([],|r|r.get::<_,String>(0))?.collect::<Result<Vec<_>,_>>()?;Ok(json!({"dates":dates,"directory":"SQLite privado do Caissa"}))}
fn backup_read(p:&Path,day:&str)->R<Value>{
 let c=user_db(p)?;let raw:String=c.query_row("SELECT payload FROM backups WHERE day=?",[day],|r|r.get(0))?;
 valid_state(&raw).ok_or("Backup inválido".into())
}
fn restore(p:&Path,b:&Value)->R<Value>{
 if b["confirm"]!="RESTAURAR"{return Err("Confirmação necessária".into())}
 let raw=payload(&backup_read(p,b["date"].as_str().ok_or("Data inválida")?)?)?;
 let mut c=user_db(p)?;let tx=c.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
 tx.execute("INSERT INTO quarantine(payload) SELECT payload FROM profile WHERE id=1",[])?;
 let rev:i64=tx.query_row("SELECT coalesce(max(revision),0)+1 FROM profile",[],|r|r.get(0))?;
 tx.execute("INSERT OR REPLACE INTO profile VALUES(1,?,?,NULL)",params![rev,raw])?;tx.commit()?;
 Ok(json!({"restored":true,"revision":rev,"quarantine":"tabela de quarentena do SQLite (perfil anterior preservado)"}))
}
fn insert_game(c:&Connection,folder:&str,g:&Value)->R<usize>{
 if folder.trim().is_empty()||folder.chars().count()>80{return Err("Pasta inválida".into())}
 let pgn=g["pgn"].as_str().filter(|s|!s.is_empty()&&s.chars().count()<=150000).ok_or("PGN inválido")?;
 let mut meta=Vec::new();for k in ["white","black","event","date","result"]{let s=g.get(k).map(|x|x.as_str().ok_or("Metadado inválido")).transpose()?.unwrap_or("");if s.chars().count()>200{return Err("Metadados excedem limite".into())}meta.push(s)}
 let mut h=Sha256::new();h.update(folder);h.update([0]);h.update(pgn);let digest=format!("{:x}",h.finalize());
 Ok(c.execute("INSERT OR IGNORE INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)",params![digest,folder,meta[0],meta[1],meta[2],meta[3],meta[4],pgn])?)
}
fn library_insert(p:&Path,b:&Value)->R<Value>{
 if serde_json::to_vec(b)?.len()>8*1024*1024{return Err("Lote excede 8 MiB".into())}
 let games=b["games"].as_array().filter(|x|(1..=100).contains(&x.len())).ok_or("Lote de 1 a 100 partidas")?;
 let folder=b.get("folder").map(|v|v.as_str().ok_or("Pasta inválida")).transpose()?.unwrap_or("Geral");
 let mut c=user_db(p)?;let tx=c.transaction()?;let mut added=0;for g in games{added+=insert_game(&tx,folder,g)?}tx.commit()?;
 let total:i64=c.query_row("SELECT count(*) FROM games",[],|r|r.get(0))?;Ok(json!({"added":added,"total":total}))
}
fn arg(path:&str,key:&str)->String{reqwest::Url::parse(&format!("https://caissa.invalid/{path}")).ok().and_then(|u|u.query_pairs().find(|(k,_)|k==key).map(|(_,v)|v.into_owned())).unwrap_or_default()}
fn library_query(p:&Path,path:&str)->R<Value>{
 let c=user_db(p)?;let q:String=arg(path,"q").chars().take(200).collect();let folder:String=arg(path,"folder").chars().take(80).collect();
 let limit=arg(path,"limit").parse::<i64>().unwrap_or(30).clamp(1,100);let offset=arg(path,"offset").parse::<i64>().unwrap_or(0).clamp(0,10000000);
 let filter=" WHERE (?1='' OR folder=?1) AND (?2='' OR instr(lower(white),lower(?2)) OR instr(lower(black),lower(?2)) OR instr(lower(event),lower(?2)) OR instr(lower(pgn),lower(?2)))";
 let total:i64=c.query_row(&format!("SELECT count(*) FROM games{filter}"),params![folder,q],|r|r.get(0))?;
 let mut s=c.prepare(&format!("SELECT id,folder,white,black,event,date,result FROM games{filter} ORDER BY id DESC LIMIT ?3 OFFSET ?4"))?;
 let rows=s.query_map(params![folder,q,limit,offset],|r|Ok(json!({"id":r.get::<_,i64>(0)?,"folder":r.get::<_,String>(1)?,"white":r.get::<_,String>(2)?,"black":r.get::<_,String>(3)?,"event":r.get::<_,String>(4)?,"date":r.get::<_,String>(5)?,"result":r.get::<_,String>(6)?})))?.collect::<Result<Vec<_>,_>>()?;
 let mut s=c.prepare("SELECT DISTINCT folder FROM games ORDER BY folder LIMIT 1000")?;let folders=s.query_map([],|r|r.get::<_,String>(0))?.collect::<Result<Vec<_>,_>>()?;Ok(json!({"rows":rows,"folders":folders,"total":total}))
}
fn library_game(p:&Path,path:&str)->R<Value>{
 let c=user_db(p)?;let id=arg(path,"id").parse::<i64>()?;
 Ok(c.query_row("SELECT id,folder,white,black,event,date,result,pgn FROM games WHERE id=?",[id],|r|Ok(json!({"id":r.get::<_,i64>(0)?,"folder":r.get::<_,String>(1)?,"white":r.get::<_,String>(2)?,"black":r.get::<_,String>(3)?,"event":r.get::<_,String>(4)?,"date":r.get::<_,String>(5)?,"result":r.get::<_,String>(6)?,"pgn":r.get::<_,String>(7)?})))?)
}
fn migrate(p:&Path,b:&Value)->R<Value>{
 let mut c=user_db(p)?;let tx=c.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
 let done:i64=tx.query_row("SELECT count(*) FROM migrations WHERE name='webview-v1'",[],|r|r.get(0))?;
 if done>0{return Ok(json!({"migrated":false,"already":true}))}
 let mut added=0;
 if let Some(games)=b["library"].as_array(){if games.len()>100{return Err("Biblioteca antiga excede limite".into())}for g in games{added+=insert_game(&tx,g["folder"].as_str().unwrap_or("Geral"),g)?}}
 if !b["profile"]["state"].is_null(){
 let raw=payload(&b["profile"]["state"])?;
 let n:i64=tx.query_row("SELECT count(*) FROM profile",[],|r|r.get(0))?;
 if n==0{let rev=b["profile"]["revision"].as_i64().unwrap_or(1).max(1);tx.execute("INSERT INTO profile VALUES(1,?,?,NULL)",params![rev,raw])?;snapshot(&tx,&raw)?;}
 else{tx.execute("INSERT INTO quarantine(payload) VALUES(?)",[raw])?;}
 }
 tx.execute("INSERT INTO migrations VALUES('webview-v1')",[])?;tx.commit()?;Ok(json!({"migrated":true,"added":added}))
}
fn diagnostics(p:&Path)->R<Value>{
 let mut results=serde_json::Map::new();
 for (name,path) in [("perfil e biblioteca",p.join("user.sqlite")),("exercícios",db(p))]{let state=if !path.exists(){"ausente"}else{match Connection::open_with_flags(&path,rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).and_then(|c|c.query_row("PRAGMA quick_check(1)",[],|r|r.get::<_,String>(0))){Ok(x) if x=="ok"=>"ok",_=>"erro"}};results.insert(name.into(),json!({"state":state,"bytes":size(&path)}));}
 Ok(json!({"version":option_env!("CARGO_PKG_VERSION"),"databases":results,"free":free(p),"cpu":std::thread::available_parallelism().map(|x|x.get()).unwrap_or(1),"syzygy":tb_status(p)}))
}
fn external_json(url:&str,query:&[(&str,&str)],token:Option<&str>,max:usize)->R<Value>{
 let cli=reqwest::blocking::Client::builder().timeout(Duration::from_secs(25)).redirect(reqwest::redirect::Policy::none()).user_agent("Caissa Android/2.0 (independent local chess analysis)").build()?;
 let mut req=cli.get(url).query(query).header("Accept","application/json");if let Some(t)=token{req=req.bearer_auth(t)}
 let resp=req.send()?;if !resp.status().is_success(){return Err(format!("Serviço externo indisponível (HTTP {}). Tente mais tarde ou use PGN manual.",resp.status()).into())}
 let mut bytes=Vec::new();resp.take((max+1) as u64).read_to_end(&mut bytes)?;if bytes.len()>max{return Err("Resposta externa excede o limite".into())}let d:Value=serde_json::from_slice(&bytes)?;if !d.is_object(){return Err("Resposta externa inválida".into())}Ok(d)
}
fn username(path:&str)->R<String>{let n=arg(path,"username").trim().to_ascii_lowercase();if !(3..=50).contains(&n.len())||!n.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'_'||b==b'-'){return Err("Nome de usuário Chess.com inválido".into())}Ok(n)}
fn valid_month(s:&str)->bool{let b=s.as_bytes();b.len()==7&&b[4]==b'/'&&b[..4].iter().all(u8::is_ascii_digit)&&matches!(&b[5..],b"01"|b"02"|b"03"|b"04"|b"05"|b"06"|b"07"|b"08"|b"09"|b"10"|b"11"|b"12")}
fn parse_archives(n:&str,d:&Value)->Value{
 let prefix=format!("https://api.chess.com/pub/player/{n}/games/");let mut months=BTreeSet::new();
 for u in d["archives"].as_array().into_iter().flatten(){if let Some(s)=u.as_str().and_then(|s|s.strip_prefix(&prefix)){if valid_month(s){months.insert(s.to_owned());}}}json!({"username":n,"months":months.into_iter().rev().collect::<Vec<_>>()})
}
fn parse_games(n:&str,month:&str,d:&Value)->Value{
 let mut games=vec![];for g in d["games"].as_array().into_iter().flatten(){if g["rules"]!="chess"||g["end_time"].as_i64().unwrap_or(0)<=0||!g["pgn"].as_str().is_some_and(|s|!s.is_empty()&&s.len()<=150000){continue}
 let w=&g["white"];let b=&g["black"];if ![w,b].iter().any(|p|p["username"].as_str().is_some_and(|s|s.eq_ignore_ascii_case(n))){continue}
 let player=|p:&Value|json!({"username":p["username"].as_str().unwrap_or("").chars().take(100).collect::<String>(),"rating":p["rating"],"result":p["result"].as_str().unwrap_or("").chars().take(40).collect::<String>()});
 games.push(json!({"white":player(w),"black":player(b),"time_class":g["time_class"],"end_time":g["end_time"],"rated":g["rated"].as_bool().unwrap_or(false),"pgn":g["pgn"]}));}
 games.sort_by_key(|g|std::cmp::Reverse(g["end_time"].as_i64().unwrap_or(0)));json!({"username":n,"month":month,"games":games})
}
fn chesscom(path:&str,archives:bool)->R<Value>{let n=username(path)?;let month=arg(path,"month");let suffix=if archives{"archives"}else{if !valid_month(&month){return Err("Mês inválido".into())}&month};let d=external_json(&format!("https://api.chess.com/pub/player/{n}/games/{suffix}"),&[],None,20*1024*1024)?;Ok(if archives{parse_archives(&n,&d)}else{parse_games(&n,&month,&d)})}
fn masters(b:&Value)->R<Value>{
 let fen=b["fen"].as_str().filter(|s|s.len()<=160).ok_or("FEN inválida")?;let _:Chess=fen.parse::<Fen>()?.into_position(CastlingMode::Standard)?;
 let token=b["token"].as_str().filter(|s|!s.is_empty());if token.is_some_and(|t|!(10..=200).contains(&t.len())||!t.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'_'||b==b'-')){return Err("Token inválido".into())}
 let d=external_json("https://explorer.lichess.ovh/masters",&[("fen",fen)],token,2*1024*1024)?;
 let pos:Chess=fen.parse::<Fen>()?.into_position(CastlingMode::Standard)?;
 let moves=d["moves"].as_array().into_iter().flatten().take(30).filter(|m|["white","draws","black"].iter().all(|k|m[*k].is_u64())&&m["uci"].as_str().is_some_and(|u|u.parse::<shakmaty::uci::UciMove>().ok().and_then(|m|m.to_move(&pos).ok()).is_some())).map(|m|json!({"uci":m["uci"],"white":m["white"],"draws":m["draws"],"black":m["black"]})).collect::<Vec<_>>();
 Ok(json!({"source":"Lichess Masters","opening":d["opening"]["name"].as_str().unwrap_or("").chars().take(150).collect::<String>(),"moves":moves}))
}
fn cache(p:&Path,b:&Value,write:bool)->R<Value>{
 let k=b["key"].as_str().filter(|s|s.len()<=2048).ok_or("Chave inválida")?;let c=user_db(p)?;
 if write{let raw=serde_json::to_string(&b["value"])?;if raw.len()>512*1024||!b["value"]["lines"].as_array().is_some_and(|a|!a.is_empty()){return Err("Avaliação inválida".into())}
 c.execute("INSERT OR REPLACE INTO evaluations VALUES(?,?,unixepoch())",params![k,raw])?;
 c.execute("DELETE FROM evaluations WHERE k IN(SELECT k FROM evaluations ORDER BY used DESC LIMIT -1 OFFSET 2000)",[])?;return Ok(json!({"ok":true}))}
 use rusqlite::OptionalExtension;let raw=c.query_row("SELECT payload FROM evaluations WHERE k=?",[k],|r|r.get::<_,String>(0)).optional()?;
 if let Some(raw)=raw{c.execute("UPDATE evaluations SET used=unixepoch() WHERE k=?",[k])?;return Ok(serde_json::from_str(&raw)?)}Ok(Value::Null)
}

#[cfg(target_os="android")]
#[tauri::command]
pub async fn mobile_request(app:tauri::AppHandle,path:String,body:Option<Value>)->Result<Value,String>{
 if path.len()>32768{return Err("Solicitação muito longa".into())}
 let p=data(&app).map_err(|e|e.to_string())?;let b=body.unwrap_or(Value::Null);
 tauri::async_runtime::spawn_blocking(move||->R<Value>{match path.split('?').next().unwrap_or(""){
 "/api/status"=>db_status(&p),
 "/api/mobile/migrate"=>migrate(&p,&b),
 "/api/profile"=>if b.is_null(){profile_read(&p)}else{profile_write(&p,&b)},
 "/api/profile/backups"=>backups(&p),
 "/api/profile/backup"=>backup_read(&p,&arg(&path,"date")),
 "/api/profile/restore-backup"=>restore(&p,&b),
 "/api/library/import"=>library_insert(&p,&b),
 "/api/library/games"=>library_query(&p,&path),
 "/api/library/game"=>library_game(&p,&path),
 "/api/chesscom/archives"=>chesscom(&path,true),
 "/api/chesscom/games"=>chesscom(&path,false),
 "/api/study/masters"=>masters(&b),
 "/api/diagnostics"=>diagnostics(&p),
 "/api/mobile/cache/get"=>cache(&p,&b,false),
 "/api/mobile/cache/put"=>cache(&p,&b,true),
 "/api/puzzles"=>query(&p,&path),
 "/api/import"=>Ok(start_db(p)),
 "/api/syzygy/status"=>Ok(tb_status(&p)),
 "/api/syzygy/install"=>start_tb(p,b["pieces"].as_u64().unwrap_or(5)),
 "/api/syzygy/cancel"=>{TB_STOP.store(true,Ordering::Relaxed);Ok(json!({"accepted":true}))},
 "/api/study/tablebase"=>tablebase(&p,&b),
 _=>Err("Recurso móvel não disponível".into())}
 }).await.map_err(|e|e.to_string())?.map_err(|e|e.to_string())
}
#[cfg(test)]
mod tests{
 #[test]fn native_user_data(){
  use super::*;
  let p=std::env::temp_dir().join(format!("caissa-user-data-{}",std::process::id()));let _=fs::remove_dir_all(&p);fs::create_dir_all(&p).unwrap();
  let state=json!({"rating":1200,"history":[],"preferences":{}});
  let game=json!({"white":"A","black":"B","event":"Teste","date":"2026.12.09","result":"*","pgn":"1.e4 e5 *","folder":"Geral"});
  assert_eq!(migrate(&p,&json!({"profile":{"revision":4,"state":state},"library":[game]})).unwrap()["added"],1);
  assert_eq!(migrate(&p,&json!({"profile":{"revision":4,"state":{"rating":1400,"history":[]}},"library":[]})).unwrap()["already"],true);
  assert_eq!(profile_read(&p).unwrap()["revision"],4);
  assert_eq!(profile_read(&p).unwrap()["state"]["rating"],1200);
  assert_eq!(profile_write(&p,&json!({"revision":3,"state":state})).unwrap()["conflict"],true);
  assert_eq!(profile_write(&p,&json!({"revision":4,"state":{"rating":1300,"history":[]}})).unwrap()["revision"],5);
  let dates=backups(&p).unwrap();let date=dates["dates"][0].as_str().unwrap();
  assert_eq!(backup_read(&p,date).unwrap()["rating"],1200);
  assert!(restore(&p,&json!({"date":date})).is_err());
  assert_eq!(restore(&p,&json!({"date":date,"confirm":"RESTAURAR"})).unwrap()["restored"],true);
  assert_eq!(profile_read(&p).unwrap()["state"]["rating"],1200);
  assert_eq!(library_insert(&p,&json!({"folder":"Geral","games":[game]})).unwrap()["added"],0);
  for i in 0..3{let gs=(0..100).map(|j|json!({"pgn":format!("[Event \"Game {}\"]\n1.e4 e5 *",i*100+j),"white":"Teste"})).collect::<Vec<_>>();assert_eq!(library_insert(&p,&json!({"folder":"Coleção","games":gs})).unwrap()["added"],100);}
  let rows=library_query(&p,"api/library/games?q=Teste&limit=30&offset=30").unwrap();assert_eq!(rows["total"],301);assert_eq!(rows["rows"].as_array().unwrap().len(),30);
  assert_eq!(library_game(&p,"api/library/game?id=1").unwrap()["pgn"],"1.e4 e5 *");
  let v=json!({"lines":[{"depth":14,"type":"cp","score":10,"pv":["e2e4"]}]});
  assert_eq!(cache(&p,&json!({"key":"test"}),false).unwrap(),Value::Null);
  cache(&p,&json!({"key":"test","value":v}),true).unwrap();assert_eq!(cache(&p,&json!({"key":"test"}),false).unwrap(),v);
  assert_eq!(diagnostics(&p).unwrap()["databases"]["perfil e biblioteca"]["state"],"ok");
  fs::remove_dir_all(p).unwrap();
 }
 #[test]fn public_archive_validation(){
  use super::*;
  assert!(username("api/chesscom/archives?username=../../bad").is_err());
  assert!(valid_month("2026/12"));assert!(!valid_month("2026/13"));
  let a=parse_archives("tester",&json!({"archives":["https://api.chess.com/pub/player/tester/games/2026/12","https://evil.example/2026/11","https://api.chess.com/pub/player/tester/games/2026/11"]}));
  assert_eq!(a["months"],json!(["2026/12","2026/11"]));
  let g=json!({"rules":"chess","end_time":1,"pgn":"1.e4 e5 *","white":{"username":"tester","rating":1000,"result":"win"},"black":{"username":"other","rating":1000,"result":"resigned"}});
  assert_eq!(parse_games("tester","2026/12",&json!({"games":[g,{"rules":"chess960","end_time":2,"pgn":"*"}]}))["games"].as_array().unwrap().len(),1);
 }

 use super::*;
 #[test]fn import_and_filter(){let p=std::env::temp_dir().join(format!("caissa-mobile-test-{}",std::process::id()));fs::create_dir_all(&p).unwrap();let csv=include_bytes!("../../../demo.csv");assert_eq!(build_db(&csv[..],&db(&p)).unwrap(),6);assert_eq!(query(&p,"api/puzzles?n=3").unwrap().as_array().unwrap().len(),3);assert_eq!(db_status(&p).unwrap()["count"],6);let all=query(&p,"api/puzzles?order=stream&n=6").unwrap();let a=all.as_array().unwrap();assert_eq!(a.len(),6);let id=a[0]["id"].as_str().unwrap();let q=query(&p,&format!("api/puzzles?order=stream&afterId={id}&n=6")).unwrap();assert_eq!(q.as_array().unwrap().len(),5);assert!(query(&p,"api/puzzles?min=3000&max=1000").is_err());fs::remove_dir_all(p).unwrap();}
 #[test]fn real_three_piece_tables(){if std::env::var("CAISSA_TEST_REAL_TB").as_deref()!=Ok("1"){return}let p=std::env::temp_dir().join(format!("caissa-syzygy-test-{}",std::process::id()));fs::create_dir_all(&p).unwrap();download_tb(&p,3).unwrap();assert_eq!(tb_status(&p)["complete_pieces"],3);let win=tablebase(&p,&json!({"fen":"k7/8/2K5/3Q4/8/8/8/8 w - - 0 1","online":false})).unwrap();assert_eq!(win["category"],"win");assert!(win["moves"].as_array().unwrap().len()>0);assert!(win["dtz"].is_number());fs::remove_dir_all(p).unwrap();}
}
