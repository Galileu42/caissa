/* Bridge native data + genuine offline Stockfish into the existing Caissa screens. */
(()=>{
const previous=window.fetch.bind(window),E=window.CaissaMobileEngine,invoke=(path,body)=>window.__TAURI__.core.invoke("mobile_request",{path,body});
const response=(x,status=200)=>new Response(JSON.stringify(x),{status,headers:{"Content-Type":"application/json"}});
let hasDB=false,engineError="";
E.ensure().catch(e=>engineError=e.message);
window.fetch=async(input,opts={})=>{
 const path=typeof input==="string"?input:input.url;if(!path.startsWith("/api/"))return previous(input,opts);
 const endpoint=path.split("?")[0];let body=null;if(typeof opts.body==="string")try{body=JSON.parse(opts.body)}catch{}
 try{
 if(endpoint==="/api/status"){const old=await(await previous(input,opts)).json(),d=await invoke(path,null);hasDB=!d.demo;return response({...old,...d,version:window.CAISSA_MOBILE_VERSION,engine:E.ready,engine_info:{state:E.ready?"ready":engineError?"error":"loading",name:E.name},engine_install:{phase:E.ready?"done":engineError?"error":"idle",message:engineError||"Preparando motor offline…"},storage:{...old.storage,...d.storage,engine:1845971,profile:new Blob([localStorage.getItem("caissa-tablet-preview-profile-v1")||""]).size}})}
 if(endpoint==="/api/puzzles"&&!hasDB)return previous(input,opts);
 if(["/api/puzzles","/api/import","/api/syzygy/status","/api/syzygy/install","/api/syzygy/cancel","/api/study/tablebase"].includes(endpoint))return response(await invoke(path,body));
 if(endpoint==="/api/engine/install"){engineError="";await E.ensure();return response({ok:true})}
 if(endpoint==="/api/analyze")return response(await E.search(body||{}));
 if(endpoint==="/api/analyze/batch")return response(await E.batch(body||{}));
 if(endpoint==="/api/analyze/progress")return response(E.progress(new URL(path,location.href).searchParams.get("id")));
 if(endpoint==="/api/analyze/cancel")return response(E.cancel(body?.request_id));
 if(endpoint==="/api/diagnostics"){const d=await invoke("/api/status",null);return response({mode:"Android · biblioteca nativa",puzzles:d.count||6,engine:E.ready?E.name:engineError||"Inicializando",storage:d.storage,syzygy:await invoke("/api/syzygy/status",null)})}
 return previous(input,opts);
 }catch(e){return response({error:String(e.message||e)},400)}
};
})();
