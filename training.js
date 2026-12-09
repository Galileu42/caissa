(function(root){
'use strict';
const DAY=86400000, clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
function elo(r,p,ok,k=24){return clamp(r+k*((ok?1:0)-1/(1+10**((p-r)/400))),0,4000)}
function setup(s){s.history=s.history||[];s.rating=Number.isFinite(s.rating)?s.rating:1200;if(!s.skills||!s.cards){s.skills={};s.cards={};for(const h of s.history)update(s,h.puzzle,h.ok,Date.parse(h.time)||Date.now(),false,h.rated!==false)}s.favorites=s.favorites||{};return s}
function update(s,p,ok,now=Date.now(),global=true,skill=true,k=24){if(global)s.rating=elo(s.rating,p.rating,ok,k);if(skill)for(const t of new Set(p.themes.split(' ').filter(Boolean))){let a=s.skills[t]||{rating:1200,n:0,wins:0};a.rating=elo(a.rating,p.rating,ok,a.n<20?40:24);a.n++;a.wins+=+ok;s.skills[t]=a}let a=s.cards[p.id]||{streak:0,interval:0,ease:2.3};if(ok){a.streak++;a.interval=a.streak===1?1:a.streak===2?3:Math.min(180,Math.round(a.interval*a.ease));a.ease=Math.min(2.7,a.ease+.05)}else{a.streak=0;a.interval=0;a.ease=Math.max(1.3,a.ease-.2)}a.due=now+(ok?a.interval*DAY:10*60000);a.puzzle=p;a.last=now;s.cards[p.id]=a;return a}
function due(s,now=Date.now()){return Object.values(s.cards).filter(a=>a.due<=now).sort((a,b)=>a.due-b.due).map(a=>a.puzzle)}
function range(s,themes){const values=themes.map(t=>s.skills[t]?.rating).filter(Number.isFinite);const r=values.length?Math.min(...values):s.rating;return [Math.max(0,Math.round(r-200)),Math.min(4000,Math.round(r+200))]}
function ratedAttempt(s,p,ok,options={}){
 const now=options.now||Date.now(),before=s.rating,seen=s.history.some(h=>h.puzzle.id===p.id),rated=options.rated!==false&&!seen;
 const ratedN=s.history.filter(h=>h.rated!==false).length,k=ratedN<30?40:ratedN<100?28:20;
 update(s,p,ok,now,rated,rated,k);
 const entry={puzzle:p,ok,time:new Date(now).toISOString(),seconds:Math.max(0,Math.round(Number(options.seconds)||0)),mistakes:(options.mistakes||[]).slice(0,20),wrongMoves:Math.max(0,Number(options.wrongMoves)||0),correctMoves:Math.max(0,Number(options.correctMoves)||0),hints:Math.max(0,Number(options.hints)||0),skipped:!!options.skipped,solvedShown:!!options.solvedShown,rated,ratingBefore:before,ratingAfter:s.rating};
 s.history.push(entry);return entry;
}
function summary(s){
 const h=s.history,rated=h.filter(x=>x.rated!==false),timed=h.filter(x=>Number.isFinite(x.seconds)&&x.seconds>=0),wins=h.filter(x=>x.ok).length;
 const correctTimed=timed.filter(x=>x.ok);let streak=0,best=0;for(const x of h){streak=x.ok?streak+1:0;best=Math.max(best,streak)}
 const recent=rated.slice(-30),recentWins=recent.filter(x=>x.ok).length,known=h.filter(x=>Number.isFinite(x.wrongMoves));
 const correctMoves=known.reduce((n,x)=>n+(x.correctMoves||0),0),wrongMoves=known.reduce((n,x)=>n+x.wrongMoves,0);
 const levels=[[800,'Iniciante'],[1200,'Fundamentos'],[1600,'Intermediário'],[2000,'Avançado'],[2400,'Especialista'],[Infinity,'Elite tática']];
 return {ratedN:rated.length,provisional:rated.length<30,wins,losses:h.length-wins,streak,best,meanSeconds:timed.length?timed.reduce((n,x)=>n+x.seconds,0)/timed.length:null,meanCorrect:correctTimed.length?correctTimed.reduce((n,x)=>n+x.seconds,0)/correctTimed.length:null,totalSeconds:timed.reduce((n,x)=>n+x.seconds,0),recentAccuracy:recent.length?100*recentWins/recent.length:null,correctMoves,wrongMoves,knownMoves:known.length,level:levels.find(x=>s.rating<x[0])[1],points:rated.filter(x=>Number.isFinite(x.ratingAfter)).slice(-60).map(x=>x.ratingAfter)};
}
// MAP logistic rating on first rated attempts; uncertainty from local posterior curvature.
function estimate(history,theme=null){
 const ids=new Set(), rows=[];
 for(const h of history){const p=h.puzzle;if(h.rated===false||!p||!Number.isFinite(p.rating)||ids.has(p.id)||(theme&&!p.themes.split(' ').includes(theme)))continue;ids.add(p.id);rows.push(h)}
 const scale=Math.log(10)/400, priorSD=350, priorPrecision=1/(priorSD*priorSD);
 let rating=1200, information=priorPrecision;
 for(let i=0;i<40;i++){let gradient=-(rating-1200)*priorPrecision;information=priorPrecision;for(const h of rows){const prob=1/(1+10**((h.puzzle.rating-rating)/400));gradient+=scale*(Number(h.ok)-prob);information+=scale*scale*prob*(1-prob)}const next=clamp(rating+clamp(gradient/information,-250,250),0,4000);if(Math.abs(next-rating)<.01){rating=next;break}rating=next}
 information=priorPrecision;for(const h of rows){const p=1/(1+10**((h.puzzle.rating-rating)/400));information+=scale*scale*p*(1-p)}
 const uncertainty=1.96/Math.sqrt(information),wins=rows.filter(h=>h.ok).length;
 return {rating:Math.round(rating),lower:Math.max(0,Math.round(rating-uncertainty)),upper:Math.min(4000,Math.round(rating+uncertainty)),n:rows.length,wins,accuracy:rows.length?100*wins/rows.length:null,provisional:rows.length<30||uncertainty>150}
}
// Independent review model: approximate expected score, not Chess.com's proprietary calibration.
const reviewClasses={brilliant:['!!','Brilhante','#26a69a'],great:['!','Ótimo','#5c8bb0'],best:['★','Melhor','#81b64c'],excellent:['✓','Excelente','#81b64c'],good:['✓','Bom','#95b776'],book:['▤','Livro','#a88865'],inaccuracy:['?!','Imprecisão','#e9b63f'],mistake:['?','Erro','#e69135'],miss:['✕','Oportunidade perdida','#e56b70'],blunder:['??','Erro grave','#ca3431']};
function expectedScore(line){if(!line||!Number.isFinite(line.score))throw Error('Avaliação indisponível');if(line.type==='mate')return line.score>0?1:0;return 1/(1+Math.exp(-.00368208*line.score))}
function reviewClassification(before,after,move,{great=false,brilliant=false,book=false,previousLoss=0}={}){
 const p=expectedScore(before),q=1-expectedScore(after),loss=move===before.pv?.[0]?0:Math.max(0,p-q);
 let kind=loss>=.20?'blunder':loss>=.10?'mistake':loss>=.05?'inaccuracy':loss>=.02?'good':loss>0?'excellent':'best';
 if(book&&loss<.02)kind='book';else if(brilliant&&loss<.02&&q>=.5)kind='brilliant';else if(great&&loss<.02)kind='great';else if(previousLoss>=.10&&p>=.75&&q<.65&&loss>=.10)kind='miss';
 return {kind,loss,accuracy:100*Math.exp(-4*loss),before:p,after:q};
}
function parseReviewPGN(text,C,startFen){
 if(typeof text!=='string'||text.length>150000)throw Error('PGN muito grande');
 const tags={};let body=text.replace(/^\s*\[([A-Za-z0-9_]+)\s+"((?:\\.|[^"\\])*)"\s*\]\s*$/gm,(_,k,v)=>{tags[k]=v.replace(/\\"/g,'"');return ''});
 if(tags.Variant&&!/^(Standard|Chess)$/i.test(tags.Variant))throw Error('Somente xadrez padrão');
 body=body.replace(/\{[^}]*\}/gs,' ').replace(/;[^\n]*/g,' ').replace(/\$\d+/g,' ');
 let main='',depth=0;for(const ch of body){if(ch==='('){depth++;continue}if(ch===')'){if(!depth)throw Error('Variante PGN inválida');depth--;continue}if(!depth)main+=ch}if(depth)throw Error('Variante PGN incompleta');
 const first=C.parse(tags.FEN||startFen);if(C.checked(first,-first.t)||first.b.some((p,i)=>p.toLowerCase()==='p'&&((i>>4)===0||(i>>4)===7)))throw Error('Posição inicial ilegal');
 const positions=[first],moves=[];const normalize=x=>x.replace(/0/g,'O').replace(/[+#?!]+$/g,'');
 for(let token of main.replace(/\d+\.(?:\.\.)?/g,' ').trim().split(/\s+/)){if(!token||token==='...'||/^(1-0|0-1|1\/2-1\/2|\*)$/.test(token))continue;if(moves.length>=400)throw Error('Limite de 400 meios-lances');const s=positions.at(-1),legal=C.legal(s),m=legal.find(m=>C.key(m)===token||normalize(C.san(s,m))===normalize(token));if(!m)throw Error('Lance inválido '+token+' (meio-lance '+(moves.length+1)+')');moves.push({uci:C.key(m),san:C.san(s,m),side:s.t,number:s.full});positions.push(C.apply(s,m))}
 return {positions,moves,tags};
}
function ratingHistory(history,limit=0,now=Date.now()){
 const rows=history.filter(x=>x.rated!==false&&Number.isFinite(x.ratingAfter)).map((x,i)=>({index:i+1,rating:x.ratingAfter,before:Number.isFinite(x.ratingBefore)?x.ratingBefore:null,time:Number.isFinite(Date.parse(x.time))?x.time:null,ok:!!x.ok,puzzleRating:Number.isFinite(x.puzzle?.rating)?x.puzzle.rating:null,seconds:Number.isFinite(x.seconds)?x.seconds:null}));
 if(limit==='7d'||limit==='30d'){const cutoff=now-(limit==='7d'?7:30)*DAY;return rows.filter(x=>x.time&&Date.parse(x.time)>=cutoff)}
 return Number(limit)>0?rows.slice(-Number(limit)):rows;
}
root.Training={setup,update,due,range,elo,ratedAttempt,summary,estimate,reviewClasses,expectedScore,reviewClassification,parseReviewPGN,ratingHistory};if(typeof module!=='undefined')module.exports=root.Training;
})(typeof window!=='undefined'?window:globalThis);
