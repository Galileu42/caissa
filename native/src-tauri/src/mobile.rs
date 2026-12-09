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
 let mut d=json!({"job":snap(&DB_JOB),"demo":true,"storage":{"puzzles":size(&db(p)),"free":free(p)},"data_path":"Biblioteca privada do Caissa no tablet"});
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
#[cfg(target_os="android")]
#[tauri::command]
pub async fn mobile_request(app:tauri::AppHandle,path:String,body:Option<Value>)->Result<Value,String>{
 if path.len()>32768{return Err("Solicitação muito longa".into())}
 let p=data(&app).map_err(|e|e.to_string())?;let b=body.unwrap_or(Value::Null);
 tauri::async_runtime::spawn_blocking(move||->R<Value>{match path.split('?').next().unwrap_or(""){
 "/api/status"=>db_status(&p),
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
 use super::*;
 #[test]fn import_and_filter(){let p=std::env::temp_dir().join(format!("caissa-mobile-test-{}",std::process::id()));fs::create_dir_all(&p).unwrap();let csv=include_bytes!("../../../demo.csv");assert_eq!(build_db(&csv[..],&db(&p)).unwrap(),6);assert_eq!(query(&p,"api/puzzles?n=3").unwrap().as_array().unwrap().len(),3);assert_eq!(db_status(&p).unwrap()["count"],6);let all=query(&p,"api/puzzles?order=stream&n=6").unwrap();let a=all.as_array().unwrap();assert_eq!(a.len(),6);let id=a[0]["id"].as_str().unwrap();let q=query(&p,&format!("api/puzzles?order=stream&afterId={id}&n=6")).unwrap();assert_eq!(q.as_array().unwrap().len(),5);assert!(query(&p,"api/puzzles?min=3000&max=1000").is_err());fs::remove_dir_all(p).unwrap();}
 #[test]fn real_three_piece_tables(){if std::env::var("CAISSA_TEST_REAL_TB").as_deref()!=Ok("1"){return}let p=std::env::temp_dir().join(format!("caissa-syzygy-test-{}",std::process::id()));fs::create_dir_all(&p).unwrap();download_tb(&p,3).unwrap();assert_eq!(tb_status(&p)["complete_pieces"],3);let win=tablebase(&p,&json!({"fen":"8/8/8/8/8/1K6/8/k2Q4 w - - 0 1","online":false})).unwrap();assert_eq!(win["category"],"win");assert!(win["moves"].as_array().unwrap().len()>0);assert!(win["dtz"].is_number());fs::remove_dir_all(p).unwrap();}
}
