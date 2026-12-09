/* Browser-only demonstration, no engine estimates or fake analysis. */
(()=>{
const puzzles=window.CAISSA_PREVIEW_PUZZLES, key='caissa-tablet-preview-profile-v1', libkey='caissa-tablet-preview-library-v1';
const load=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};
let profile=load(key,{revision:0,state:null}),library=load(libkey,[]);
const store=(k,v)=>{localStorage.setItem(k,JSON.stringify(v))};
const themes={};for(const p of puzzles)for(const tag of p.themes.split(' '))themes[tag]=(themes[tag]||0)+1;
const response=(d,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
const unavailable=()=>response({error:'Disponível na edição desktop. Esta prévia não executa Stockfish, Syzygy ou serviços do servidor.'},501);
const original=window.fetch.bind(window);
window.fetch=async(input,opts={})=>{
const raw=typeof input==='string'?input:input.url;if(!raw.startsWith('/api/'))return original(input,opts);
const u=new URL(raw,'https://preview.invalid'),q=u.searchParams,p=u.pathname,post=opts.method==='POST';
let data={};if(post&&typeof opts.body==='string')try{data=JSON.parse(opts.body)}catch{}
try{
if(p==='/api/status')return response({count:puzzles.length,demo:true,source:'Amostra oficial Lichess',themes:Object.entries(themes).map(([tag,count])=>({tag,count})),job:{phase:'idle',message:'Prévia: amostra de exercícios disponível.'},version:'1.9.0 · prévia tablet',engine:false,engine_info:{state:'unavailable'},engine_install:{phase:'idle',message:'Stockfish não disponível nesta prévia.'},storage:{puzzles:0,engine:0,profile:0,free:0},data_path:'Armazenamento deste navegador',update_url:'',pending:false,auto_restart:false});
if(p==='/api/profile'){if(!post)return response(profile);if(data.revision!==profile.revision)return response({error:'Perfil alterado'},409);const next={revision:profile.revision+1,state:data.state};store(key,next);profile=next;return response({revision:profile.revision})}
if(p==='/api/puzzles'){const tags=q.getAll('theme'),excluded=new Set(q.getAll('exclude')),lo=Number(q.get('min')||0),hi=Number(q.get('max')||3500),pop=Number(q.get('pop')||-100),order=q.get('order'),cursor=q.get('afterId'),ceiling=q.get('beforeId');let rows=puzzles.filter(x=>x.rating>=lo&&x.rating<=hi&&x.popularity>=pop&&!excluded.has(x.id)&&(!tags.length||(q.get('mode')==='all'?tags.every(t=>x.themes.split(' ').includes(t)):tags.some(t=>x.themes.split(' ').includes(t)))));if(order==='streamRating'){rows=rows.filter(x=>!cursor||x.rating>Number(q.get('afterRating'))||x.rating===Number(q.get('afterRating'))&&x.id>cursor).sort((a,b)=>a.rating-b.rating||a.id.localeCompare(b.id))}else if(order==='stream'){rows=rows.filter(x=>(!cursor||x.id>cursor)&&(!ceiling||x.id<=ceiling)).sort((a,b)=>a.id.localeCompare(b.id))}else if(order==='asc')rows.sort((a,b)=>a.rating-b.rating);else for(let i=rows.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[rows[i],rows[j]]=[rows[j],rows[i]]}return response(rows.slice(0,Math.min(200,Number(q.get('n')||20))))}
if(p==='/api/update/check')return response({configured:false,available:false,pending:false,current:'1.9.0'});
if(p==='/api/syzygy/status')return response({phase:'idle',installed_files:0,installed_bytes:0,complete_pieces:0,directory:'Disponível na edição desktop',free:0,message:'Não disponível nesta prévia.'});
if(p==='/api/analyze/cancel')return response({cancelled:true});
if(p==='/api/analyze/progress')return response({lines:[]});
if(p==='/api/profile/backups')return response({dates:[]});
if(p==='/api/diagnostics')return response({mode:'prévia web',library:library.length,engine:'indisponível'});
if(p==='/api/library/import'&&post){let next=library.slice(),added=0;for(const g of data.games||[]){if(next.some(x=>x.folder===data.folder&&x.pgn===g.pgn))continue;if(next.length>=100)break;next.push({...g,folder:data.folder,id:next.length+1});added++}store(libkey,next);library=next;return response({added})}
if(p==='/api/library/games'){const needle=(q.get('q')||'').toLowerCase(),folder=q.get('folder')||'',offset=Number(q.get('offset')||0),limit=Number(q.get('limit')||30),rows=library.filter(x=>(!folder||x.folder===folder)&&JSON.stringify(x).toLowerCase().includes(needle));return response({total:rows.length,folders:[...new Set(library.map(x=>x.folder))],rows:rows.slice(offset,offset+limit)})}
if(p==='/api/library/game'){const g=library.find(x=>String(x.id)===q.get('id'));return g?response(g):response({error:'Partida não encontrada'},404)}
return unavailable();
}catch(e){return response({error:'Armazenamento indisponível ou cheio. Exporte seu progresso. '+e.message},400)}
};
})();
