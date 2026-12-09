/* Native services with one-time, non-destructive migration from the preview. */
(()=>{
const previous=window.fetch.bind(window),E=window.CaissaMobileEngine,invoke=(path,body)=>window.__TAURI__.core.invoke("mobile_request",{path,body});
const response=(x,status=200)=>new Response(JSON.stringify(x),{status,headers:{"Content-Type":"application/json"}});
let hasDB=false,engineError="",migration=null;
function migrate(){
 if(migration)return migration;
 migration=(async()=>{
  const parse=(key,fallback)=>{const raw=localStorage.getItem(key);return raw===null?fallback:JSON.parse(raw)};
  return invoke("/api/mobile/migrate",{profile:parse("caissa-tablet-preview-profile-v1",null),library:parse("caissa-tablet-preview-library-v1",[])});
 })().catch(e=>{migration=null;throw e});
 return migration;
}
const userEndpoints=["/api/profile","/api/profile/backups","/api/profile/backup","/api/profile/restore-backup","/api/library/import","/api/library/games","/api/library/game"];
E.ensure().catch(e=>engineError=e.message);
async function cachedBatch(body){
 if(!Array.isArray(body.fens)||body.fens.length<1||body.fens.length>4)throw Error("Bloco inválido");
 const variant=E.name,depth=Math.max(8,Math.min(22,Math.floor(Number(body.depth)||14))),results=[];
 for(const fen of body.fens){
  if(E.isCancelled(body.request_id))throw Error("Busca cancelada");
  const key=JSON.stringify([variant,depth,body.multipv??3,body.hash_mb??64,fen]);let hit=null;
  try{hit=await invoke("/api/mobile/cache/get",{key})}catch{}
  if(hit?.lines?.length&&hit.lines.every(x=>x.depth>=depth)){results.push(hit);continue}
  const r=await E.search({...body,fen,batch:true});results.push(r);
  if(r.lines?.length&&r.lines.every(x=>x.depth>=depth))try{await invoke("/api/mobile/cache/put",{key,value:r})}catch{}
 }
 return {results};
}
window.fetch=async(input,opts={})=>{
 const path=typeof input==="string"?input:input.url;if(!path.startsWith("/api/"))return previous(input,opts);
 const endpoint=path.split("?")[0];let body=null;if(typeof opts.body==="string")try{body=JSON.parse(opts.body)}catch{}
 try{
 if(endpoint==="/api/status"){const old=await(await previous(input,opts)).json(),d=await invoke(path,null);hasDB=!d.demo;return response({...old,...d,version:window.CAISSA_MOBILE_VERSION,engine:E.ready,engine_info:{state:E.ready?"ready":engineError?"error":"loading",name:E.name,path:"Motor offline incluído no APK"},engine_install:{phase:E.ready?"done":engineError?"error":"idle",message:engineError||"Preparando motor offline…"},storage:{...old.storage,...d.storage,engine:window.CAISSA_ENGINE_BYTES||1845971},data_path:"Biblioteca privada no Android"})}
 if(userEndpoints.includes(endpoint)){await migrate();const d=await invoke(path,body);return response(d,d?.conflict?409:200)}
 if(endpoint==="/api/puzzles"&&!hasDB)return previous(input,opts);
 if(["/api/puzzles","/api/import","/api/syzygy/status","/api/syzygy/install","/api/syzygy/cancel","/api/study/tablebase","/api/study/masters","/api/chesscom/archives","/api/chesscom/games"].includes(endpoint))return response(await invoke(path,body));
 if(endpoint==="/api/engine/install"){engineError="";await E.ensure();return response({ok:true})}
 if(endpoint==="/api/analyze")return response(await E.search(body||{}));
 if(endpoint==="/api/analyze/batch")return response(await cachedBatch(body||{}));
 if(endpoint==="/api/analyze/progress")return response(E.progress(new URL(path,location.href).searchParams.get("id")));
 if(endpoint==="/api/analyze/cancel")return response(E.cancel(body?.request_id));
 if(endpoint==="/api/diagnostics"){await migrate();return response({...await invoke(path,null),engine:E.ready?E.name:engineError||"Inicializando",engine_session:{ready:E.ready,threads:1}})}
 return previous(input,opts);
 }catch(e){return response({error:String(e.message||e)},400)}
};
window.CaissaMobileRefreshEngine=()=>{engineError="";return E.ensure().catch(e=>{engineError=e.message;throw e})};
})();
