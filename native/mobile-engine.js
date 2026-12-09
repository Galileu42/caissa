/* Stockfish 19 Lite single-thread WASM. Actual UCI, never simulated. */
(()=>{
let variant="lite";try{if(localStorage.getItem("caissa-engine-variant")==="full")variant="full"}catch{}let worker=null,ready=false,init=null,active=null,queue=Promise.resolve(),pending=0;const name=()=>variant==="full"?"Stockfish 19 completo":"Stockfish 19 Lite";const progress=new Map(),cancelled=new Set();
const url=()=>new URL("engine/stockfish-19-"+(variant==="lite"?"lite-":"")+"single.js",location.href);
function kill(reason){ready=false;init=null;if(worker){worker.terminate();worker=null}if(active){const a=active;active=null;clearTimeout(a.timer);a.reject(Error(reason))}}
function ensure(){
 if(ready&&worker)return Promise.resolve();if(init)return init;
 init=new Promise((resolve,reject)=>{let timer;try{worker=new Worker(url());timer=setTimeout(()=>{kill("Stockfish não iniciou");reject(Error("Motor indisponível"));},60000);
 worker.onerror=e=>{clearTimeout(timer);kill("Falha no Stockfish: "+e.message);reject(Error("Falha ao carregar motor offline"))};
 worker.onmessage=e=>{for(const line of String(e.data).split(/\r?\n/)){if(line==="uciok"){worker.postMessage("isready");continue}if(line==="readyok"&&!ready){clearTimeout(timer);ready=true;resolve();continue}if(active)receive(line)}};
 worker.postMessage("uci")}catch(e){clearTimeout(timer);kill(e.message);reject(e)}});
 return init;
}
function receive(line){
 const a=active;if(!a)return;
 const m=line.match(/\bdepth (\d+).*?\bmultipv (\d+).*?\bscore (cp|mate) (-?\d+).*?\bpv (.+)/);
 if(m&&!/\b(?:lowerbound|upperbound)\b/.test(line)){const item={depth:+m[1],type:m[3],score:+m[4],pv:m[5].trim().split(/\s+/)};const w=line.match(/\bwdl (\d+) (\d+) (\d+)/);if(w)item.wdl=w.slice(1).map(Number);a.lines.set(+m[2],item);a.nodes=+(line.match(/\bnodes (\d+)/)?.[1]||0);a.nps=+(line.match(/\bnps (\d+)/)?.[1]||0);if(a.id){progress.set(a.id,{status:"running",fen:a.fen,depth:item.depth,lines:[...a.lines].sort((x,y)=>x[0]-y[0]).map(x=>x[1]),nodes:a.nodes,nps:a.nps,tbhits:0});while(progress.size>32)progress.delete(progress.keys().next().value)}}
 if(line.startsWith("bestmove ")){clearTimeout(a.timer);active=null;const d={bestmove:line.split(" ")[1],lines:[...a.lines].sort((x,y)=>x[0]-y[0]).map(x=>x[1]),engine:name(),requested:a.requested,skill:a.skill,elapsed_ms:Math.round(performance.now()-a.start),threads:1,hash_mb:a.hash,target_depth:a.depth,nodes:a.nodes,nps:a.nps,tbhits:0};if(a.id)progress.set(a.id,{...d,status:"done",fen:a.fen});if(a.id&&cancelled.has(a.id)){a.reject(Error("Busca cancelada"))}else a.resolve(d)}
}
async function search(d){
 if(typeof d.fen!=="string"||d.fen.length>160||/[\r\n]/.test(d.fen))throw Error("FEN inválida");if(d.request_id&&cancelled.has(d.request_id))throw Error("Busca cancelada");
 await ensure();if(d.request_id&&cancelled.has(d.request_id))throw Error("Busca cancelada");
 const depth=Math.max(8,Math.min(d.live?40:22,Math.floor(Number(d.depth)||16))),requested=Number(d.multipv??3),multipv=requested===0?218:requested,skill=Math.max(0,Math.min(20,Math.floor(Number(d.skill??20)))),hash=Math.max(16,Math.min(128,Math.floor(Number(d.hash_mb)||64)));
 if(![0,1,3,5,10,20].includes(requested))throw Error("Variantes inválidas");
 return new Promise((resolve,reject)=>{const a={id:d.request_id,fen:d.fen,lines:new Map(),depth,requested,skill,hash,start:performance.now(),nodes:0,nps:0,resolve,reject};active=a;
 const cmd=s=>worker.postMessage(s);
 cmd("setoption name Hash value "+hash);cmd("setoption name MultiPV value "+multipv);cmd("setoption name Skill Level value "+skill);cmd("setoption name UCI_ShowWDL value true");cmd("position fen "+d.fen);
 cmd(d.continuous&&d.live?"go infinite":"go depth "+depth+(!d.live&&!d.batch?" movetime 10000":""));
 a.timer=setTimeout(()=>{if(active===a){cmd("stop");a.timer=setTimeout(()=>{if(active===a)kill("Tempo máximo de análise excedido")},5000)}},d.continuous&&d.live?600000:d.live||d.batch?180000:15000)
 });
}
function enqueue(fn){pending++;const next=queue.then(fn);queue=next.catch(()=>{});return next.finally(()=>pending--)}
async function select(v){if(!["lite","full"].includes(v))throw Error("Motor inválido");if(pending||active)throw Error("Encerre a análise antes de trocar o motor.");if(init&&!ready)await init.catch(()=>{});if(v!==variant){kill("Troca de motor");variant=v;progress.clear();}try{await ensure();localStorage.setItem("caissa-engine-variant",v)}catch(e){if(v==="full"){kill("Falha no motor completo");variant="lite";localStorage.setItem("caissa-engine-variant","lite");await ensure().catch(()=>{});}throw e}return name()}
window.CaissaMobileEngine={get name(){return name()},get variant(){return variant},select,isCancelled:id=>Boolean(id&&cancelled.has(id)),ensure,get ready(){return ready},search:d=>enqueue(()=>search(d)),batch:d=>enqueue(async()=>{if(!Array.isArray(d.fens)||d.fens.length<1||d.fens.length>4)throw Error("Bloco inválido");const results=[];for(const fen of d.fens)results.push(await search({...d,fen,batch:true}));return {results}}),progress:id=>progress.get(id)||{status:"waiting",lines:[]},cancel:id=>{if(id){cancelled.add(id);while(cancelled.size>100)cancelled.delete(cancelled.values().next().value);if(active?.id===id){worker.postMessage("stop");const a=active;setTimeout(()=>{if(active===a)kill("Busca cancelada")},2000)}}return{cancelled:true}}};
})();
