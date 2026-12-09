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
function expectedScore(line){if(!line||!Number.isFinite(line.score))throw Error('Avaliação indisponível');if(line.type==='mate')return line.score>0?1:0;if(Array.isArray(line.wdl)&&line.wdl.length===3&&line.wdl.every(x=>Number.isFinite(x)&&x>=0)&&line.wdl.reduce((a,b)=>a+b,0)===1000)return (line.wdl[0]+line.wdl[1]/2)/1000;return 1/(1+Math.exp(-.00368208*line.score))}
function reviewClassification(before,after,move,{great=false,brilliant=false,book=false,previousLoss=0,playedLine=null,forced=false}={}){
 const p=expectedScore(before),q=playedLine?expectedScore(playedLine):1-expectedScore(after),best=move===before.pv?.[0],loss=best?0:Math.max(0,p-q);
 let kind=loss>=.20?'blunder':loss>=.10?'mistake':loss>=.05?'inaccuracy':loss>=.02?'good':best?'best':'excellent';
 if(book&&loss<.02)kind='book';else if(brilliant&&loss<.02&&q>=.5)kind='brilliant';else if(great&&loss<.02)kind='great';else if(previousLoss>=.10&&p>=.75&&q<.65&&loss>=.10)kind='miss';
 return {kind,loss,accuracy:Math.max(0,Math.min(100,100*Math.exp(-4.8*loss))),before:p,after:q,forced,weight:forced?0:book&&loss<.02?.5:1+Math.min(1,loss*5)};
}
// Transparent independent score: combine weighted arithmetic and harmonic means.
// Exclude forced moves unless no alternative exists anywhere; penalize costly errors.
function gameAccuracy(rows){if(!rows.length)return null;let active=rows.filter(x=>x.weight>0);if(!active.length)return null;let w=0,a=0,h=0;for(const x of active){w+=x.weight;a+=x.weight*x.accuracy;h+=x.weight/Math.max(1,x.accuracy)}return Math.max(0,Math.min(100,(a/w+w/h)/2))}
function reviewMotifs(C,pos,move){const next=C.apply(pos,move),side=pos.t,from=move[1],piece=next.b[from].toLowerCase(),value={p:1,n:3,b:3,r:5,q:9,k:100},names={p:'peão',n:'cavalo',b:'bispo',r:'torre',q:'dama',k:'rei'},out=[];const dirs={n:[-33,-31,-18,-14,14,18,31,33],b:[-17,-15,15,17],r:[-16,-1,1,16],q:[-17,-16,-15,-1,1,15,16,17],k:[-17,-16,-15,-1,1,15,16,17],p:[-16*side-1,-16*side+1]};const targets=[];const on=i=>i>=0&&i<128&&!(i&0x88);const sliding=['b','r','q'].includes(piece);for(const d of dirs[piece]||[]){let first=null;for(let i=from+d;on(i);i+=d){const p=next.b[i];if(p!=='.'){if(C.side(p)===-side){if(first===null){if(value[p.toLowerCase()]>=3)targets.push(i);first=i;if(!sliding||p.toLowerCase()==='k')break}else{if(p.toLowerCase()==='k')out.push('Cravada absoluta: '+names[next.b[first].toLowerCase()]+' em '+C.sq(first)+' está entre a peça atacante e o rei.');break}}else break}if(!sliding)break}}if(targets.length>=2)out.push('Ataque duplo: a peça em '+C.sq(from)+' ataca '+targets.map(i=>names[next.b[i].toLowerCase()]+' em '+C.sq(i)).join(' e ')+'. Isso não garante ganho de material.');return out}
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

// PGN RAV tree. Position before the preceding move is the variation root.
function parseStudyTree(text,C,startFen){
 if(typeof text!=='string'||text.length>150000)throw Error('PGN muito grande');
 const tags={};let body=text.replace(/^\s*\[([A-Za-z0-9_]+)\s+"((?:\\.|[^"\\])*)"\s*\]\s*$/gm,(_,k,v)=>{tags[k]=v.replace(/\\(["\\])/g,'$1');return ''});
 if(tags.Variant&&!/^(Standard|Chess)$/i.test(tags.Variant))throw Error('Somente xadrez padrão');
 const initial=C.parse(tags.FEN||startFen),root={fen:C.fen(initial),children:[],comment:'',nags:[]};if(C.checked(initial,-initial.t))throw Error('Posição ilegal');
 const tokens=body.match(/\{[^}]*\}|;[^\n]*|\(|\)|\$\d+|\d+\.(?:\.\.)?|[^\s(){};$]+/g)||[],stack=[];let current=root,parent=null,count=0;
 const normalize=x=>x.replace(/0/g,'O').replace(/[+#?!]+$/g,'');
 for(const token of tokens){
  if(token[0]==='{'||token[0]===';'){current.comment=(current.comment+' '+(token[0]==='{'?token.slice(1,-1):token.slice(1))).trim().slice(0,2000);continue}
  if(token[0]==='$'){if(current.nags.length<12)current.nags.push(token);continue}
  if(token==='('){if(!parent||stack.length>=32)throw Error('Variante PGN inválida');stack.push([current,parent]);current=parent;parent=null;continue}
  if(token===')'){if(!stack.length)throw Error('Variante PGN inválida');[current,parent]=stack.pop();continue}
  if(/^(?:\d+\.(?:\.\.)?|\.\.\.|1-0|0-1|1\/2-1\/2|\*)$/.test(token))continue;
  if(++count>3000)throw Error('Limite de 3000 meios-lances na árvore');
  const p=C.parse(current.fen),m=C.legal(p).find(m=>C.key(m)===token||normalize(C.san(p,m))===normalize(token));if(!m)throw Error('Lance inválido na árvore: '+token);
  const uci=C.key(m),node={fen:C.fen(C.apply(p,m)),uci,san:C.san(p,m),comment:'',nags:[],children:[]};const existing=current.children.find(x=>x.uci===uci);parent=current;if(existing)current=existing;else{current.children.push(node);current=node}
  const suffix=token.match(/[!?]+$/)?.[0],nag={'!':'$1','?':'$2','!!':'$3','??':'$4','!?':'$5','?!':'$6'}[suffix];if(nag&&!current.nags.includes(nag))current.nags.push(nag)
 }
 if(stack.length)throw Error('Variante PGN incompleta');return {tags,root};
}
function exportStudyTree(tree,C,startFen){
 const quote=x=>String(x).replace(/\\/g,'\\\\').replace(/"/g,'\\"').replace(/[\r\n]/g,' '),tags={...tree.tags};if(tree.root.fen!==startFen){tags.SetUp='1';tags.FEN=tree.root.fen}
 const comment=x=>x?'{'+String(x).replace(/[{}]/g,'').replace(/\r?\n/g,' ')+'}':'';
 function moveText(parent,n){const p=C.parse(parent.fen);return [p.full+(p.t===1?'.':'...'),n.san,...(n.nags||[]).filter(x=>/^\$\d+$/.test(x)),comment(n.comment)].filter(Boolean).join(' ')}
 function line(parent){if(!parent.children.length)return '';const [main,...alts]=parent.children;return [moveText(parent,main),...alts.map(n=>'('+moveText(parent,n)+' '+line(n)+')'),line(main)].filter(Boolean).join(' ')}
 return Object.entries(tags).filter(([k])=>/^[A-Za-z0-9_]+$/.test(k)).map(([k,v])=>'['+k+' "'+quote(v)+'"]').join('\n')+'\n\n'+[comment(tree.root.comment),line(tree.root),/^(1-0|0-1|1\/2-1\/2)$/.test(tags.Result)?tags.Result:'*'].filter(Boolean).join(' ');
}
function strategicFeatures(C,p,side){
 const pawns=[],opp=[],pieces=[];for(let i=0;i<128;i++)if(!(i&0x88)){const x=p.b[i];if(C.side(x)===side){pieces.push(i);if(x.toLowerCase()==='p')pawns.push(i)}else if(C.side(x)===-side&&x.toLowerCase()==='p')opp.push(i)}
 const files=Array.from({length:8},(_,f)=>pawns.filter(i=>(i&7)===f).length);
 const isolated=pawns.filter(i=>!files[(i&7)-1]&&!files[(i&7)+1]).length,doubled=files.reduce((n,x)=>n+Math.max(0,x-1),0),passed=pawns.filter(i=>!opp.some(j=>Math.abs((i&7)-(j&7))<=1&&((i>>4)-(j>>4))*side>0)).length;
 const home=side===1?7:0,developed=pieces.filter(i=>['n','b'].includes(p.b[i].toLowerCase())&&(i>>4)!==home).length,openRooks=pieces.filter(i=>p.b[i].toLowerCase()==='r'&&!files[i&7]&&!opp.some(j=>(j&7)===(i&7))).length;
 const mobility=C.legal({...p,t:side,ep:p.t===side?p.ep:-1}).length,king=p.b.indexOf(side===1?'K':'k'),shield=pawns.filter(i=>Math.abs((i&7)-(king&7))<=1&&((king>>4)-(i>>4))*side===1).length;
 return {isolated,doubled,passed,developed,openRooks,mobility,shield};
}
function strategicChanges(C,before,after){
 const side=before.t,a=strategicFeatures(C,before,side),b=strategicFeatures(C,after,side),messages=[];
 for(const [key,phrase] of [['passed','peões passados'],['isolated','peões isolados'],['doubled','peões dobrados'],['developed','peças menores fora da fileira inicial'],['openRooks','torres em colunas abertas'],['shield','peões na fileira imediatamente à frente do rei']])if(a[key]!==b[key])messages.push(phrase+': '+a[key]+' → '+b[key]+'.');
 return messages;
}


// Academy analytics: distinct first attempts, recent windows, and transparent intervals.
function recentThemeStats(history,now=Date.now(),days=30){
 const seen=new Set(),out={};for(const h of history.slice().reverse()){if(h.rated===false||!h.puzzle?.id||seen.has(h.puzzle.id)||!Number.isFinite(Date.parse(h.time))||Date.parse(h.time)<now-days*86400000)continue;seen.add(h.puzzle.id);
 for(const t of new Set((h.puzzle.themes||'').split(' ').filter(Boolean))){const r=out[t]||{n:0,correct:0,seconds:0,timed:0};r.n++;r.correct+=+!!h.ok;if(Number.isFinite(h.seconds)&&h.seconds>=0){r.seconds+=h.seconds;r.timed++}out[t]=r}}
 return Object.entries(out).map(([theme,r])=>{const p=r.correct/r.n,z=1.96,d=1+z*z/r.n,center=(p+z*z/(2*r.n))/d,margin=z*Math.sqrt(p*(1-p)/r.n+z*z/(4*r.n*r.n))/d;return {theme,n:r.n,correct:r.correct,accuracy:Math.round(p*100),lower:Math.max(0,Math.round((center-margin)*100)),upper:Math.min(100,Math.round((center+margin)*100)),meanSeconds:r.timed?Math.round(r.seconds/r.timed):null}}).sort((a,b)=>b.n-a.n);
}
function studyCalendar(history,drills,days=35,now=new Date()){
 const dates=new Map();const key=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
 for(let i=days-1;i>=0;i--){const d=new Date(now);d.setDate(d.getDate()-i);dates.set(key(d),{date:key(d),attempts:0,seconds:0})}
 for(const r of [...history,...drills]){const date=new Date(r.time);if(!Number.isFinite(date.getTime()))continue;const x=dates.get(key(date));if(!x)continue;x.attempts++;if(Number.isFinite(r.seconds)&&r.seconds>=0)x.seconds+=r.seconds}
 return [...dates.values()];
}
// Split game files on top-level result markers, preserving tags, comments and RAV.
function splitPGNGames(raw,max=10000){
 if(typeof raw!=='string'||raw.length>40*1024*1024)throw Error('PGN excede 40 MiB');
 raw=raw.replace(/^\uFEFF/,'');const out=[];let start=0,depth=0,comment=false,line=false,tag=false,quote=false,escaped=false;
 for(let i=0;i<raw.length;i++){const ch=raw[i];if(line){if(ch==='\n')line=false;continue}if(comment){if(ch==='}')comment=false;continue}if(tag){if(escaped){escaped=false;continue}if(ch==='\\'&&quote){escaped=true;continue}if(ch==='"')quote=!quote;else if(ch===']'&&!quote)tag=false;continue}
 if(ch==='{'){comment=true;continue}if(ch===';'){line=true;continue}if(ch==='['&&depth===0){tag=true;continue}if(ch==='('){depth++;continue}if(ch===')'){depth=Math.max(0,depth-1);continue}if(depth||i>0&&!/\s/.test(raw[i-1]))continue;
 const token=raw.slice(i,i+8).match(/^(1\/2-1\/2|1-0|0-1|\*)(?=$|\s)/);if(token){const end=i+token[0].length,part=raw.slice(start,end).trim();if(part)out.push(part);start=end;i=end-1;if(out.length>max)throw Error('Limite de '+max+' partidas por importação')}
 }const rest=raw.slice(start).trim();if(rest)out.push(rest);if(out.length>max)throw Error('Limite de partidas excedido');return out;
}
function candidateFeedback(reference,after){
 const best=expectedScore(reference),score=1-expectedScore(after),loss=Math.max(0,best-score);
 return {score,loss,acceptable:loss<=.035,label:loss<=.035?'Alternativa equivalente na profundidade analisada':loss<=.08?'Imprecisão':loss<=.15?'Erro':'Erro grave'};
}


// Curated curriculum and reference games; factual move scores, original teaching notes.
const extraLessons=[
 ['Fundamentos','Xeque e fuga','4k3/8/8/8/8/8/4r3/4K3 w - - 0 1','Qual lance captura a torre atacante?',['Kxe2','Kd1','Kf1'],0,'O rei pode capturar uma peça que não esteja protegida. Aqui Kxe2 é legal.'],
 ['Fundamentos','Roque curto','4k3/8/8/8/8/8/8/4K2R w K - 0 1','Qual é a notação do roque curto?',['O-O','O-O-O','Rhf1'],0,'O rei vai a g1 e a torre a f1. O rei não pode passar por casa atacada.'],
 ['Fundamentos','Promoção','7k/P7/8/8/8/8/8/4K3 w - - 0 1','A promoção pode ser feita em quais peças?',['Apenas dama','Dama, torre, bispo ou cavalo','Rei ou dama'],1,'Ao chegar à oitava fileira, o peão deve se transformar em uma das quatro peças permitidas.'],
 ['Fundamentos','En passant','4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2','Qual captura especial está disponível?',['exd6','exf6','e6'],0,'O peão branco em e5 pode capturar em d6 imediatamente após d7-d5.'],
 ['Fundamentos','Afogamento','7k/5Q2/6K1/8/8/8/8/8 b - - 0 1','Qual é o resultado desta posição?',['Mate','Afogamento, empate','Pretas ganham'],1,'As pretas não têm lance legal e o rei não está em xeque.'],
 ['Fundamentos','Material insuficiente','4k3/8/8/8/8/8/8/2B1K3 w - - 0 1','Rei e bispo contra rei podem dar mate legalmente?',['Sim','Não'],1,'Um bispo e o rei, sozinhos, não conseguem construir uma posição de mate.'],
 ['Fundamentos','Peão e centro','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','Qual lance ocupa diretamente uma casa central?',['a3','e4','h3'],1,'e4 ocupa o centro e abre caminhos ao bispo e à dama.'],
 ['Intermediário','Garfo de cavalo','4k3/8/8/3q4/8/4N3/8/4K3 w - - 0 1','Qual lance dá xeque e ataca a dama?',['Nf5','Nc4','Nxd5'],2,'Nxd5 captura a dama, mas não dá xeque. Esta questão é sobre reconhecer a captura; compare antes de escolher.'],
 ['Intermediário','Cravada absoluta','4k3/4n3/8/8/8/8/8/K3R3 b - - 0 1','O cavalo preto de e7 pode se mover?',['Sim','Não'],1,'Qualquer movimento do cavalo exporia o rei ao ataque da torre.'],
 ['Intermediário','Ataque descoberto','4k3/8/8/8/8/4N3/8/K3R3 w - - 0 1','Qual peça dá xeque quando o cavalo sai da coluna e?',['A torre','O rei','O cavalo necessariamente'],0,'A torre passa a atacar o rei na coluna e.'],
 ['Intermediário','Oitava fileira','6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1','Qual lance dá mate?',['Ra8#','Ra7','Kf2'],0,'A torre domina a oitava fileira e os peões pretos bloqueiam a fuga do próprio rei.'],
 ['Intermediário','Bispo fora da cadeia','4k3/8/8/8/8/3P4/2P1P3/2B1K3 w - - 0 1','O que costuma melhorar a atividade do bispo?',['Abrir diagonais seguras','Colocar mais peões em sua frente','Deixá-lo imóvel'],0,'A atividade depende de diagonais disponíveis e alvos, sem expor o rei.'],
 ['Intermediário','Coluna semiaberta','4k3/8/3p4/8/8/8/8/3RK3 w - - 0 1','A coluna d é semiaberta para quem?',['Brancas','Pretas','Nenhum'],0,'Não há peões brancos em d, mas existe um peão preto.'],
 ['Intermediário','Peões conectados','4k3/8/8/8/3PP3/8/8/4K3 w - - 0 1','Os peões d4 e e4 estão em:',['Colunas vizinhas','Uma única coluna','Fileiras diferentes'],0,'São peões conectados; o apoio mútuo depende de sua posição na diagonal.'],
 ['Intermediário','Peça desprotegida','4k3/8/8/8/3q4/8/8/4K2R w - - 0 1','O que deve verificar antes de capturar material?',['Se a captura é legal e a recaptura possível','Apenas o valor nominal','Apenas a cor da peça'],0,'Compare o ganho material com a segurança e as respostas adversárias.'],
 ['Intermediário','Desenvolvimento','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','Qual lance desenvolve uma peça menor?',['Nf3','a3','h4'],0,'Nf3 ativa um cavalo, controla o centro e aproxima o roque.'],
 ['Avançado','Oposição direta','8/4k3/8/4K3/4P3/8/8/8 w - - 0 1','Os reis em e5 e e7 estão separados por quantas casas?',['Uma','Duas','Três'],0,'Existe uma casa entre os reis; o lado a jogar precisa avaliar o efeito da oposição e do peão.'],
 ['Avançado','Peão distante','8/4k3/8/8/P7/8/4K3/8 w - - 0 1','O que determina se o rei alcança o peão?',['A regra do quadrado e os tempos','Apenas a quantidade de peões','O valor do rei'],0,'Conte a distância até a promoção e a distância do rei às casas de interceptação.'],
 ['Avançado','Torre atrás do passado','8/4k3/8/4P3/8/8/4K3/4R3 w - - 0 1','Por que uma torre atrás do peão pode ser útil?',['Apoia seu avanço à distância','Impede toda defesa','Garante mate'],0,'A torre pode apoiar o avanço na coluna, mas a posição do rei adversário também importa.'],
 ['Avançado','Trocas e conversão','6k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1','Com vantagem material, qual é uma boa prática?',['Trocar peças quando isso preserva a vitória','Trocar todas as peças sem cálculo','Nunca trocar'],0,'Simplificar pode reduzir contrajogo, mas finais de peões e afogamento precisam ser calculados.'],
 ['Avançado','Defesa ativa','8/4k3/4p3/8/4P3/5K2/R7/7r w - - 0 1','O que procurar em uma posição inferior?',['Contrajogo ativo e recursos concretos','Apenas esperar','Sacrificar sempre a torre'],0,'A atividade das peças pode criar ameaças ou empates, mas precisa ser verificada.'],
 ['Avançado','Expectativa de resultado','4k3/8/8/8/8/8/4K3/8 w - - 0 1','Com WDL 200/600/200, qual a expectativa de pontuação?',['20%','50%','80%'],1,'Vitória vale 1 e empate vale 0,5: 0,2 + 0,5 × 0,6 = 0,5.'],
 ['Avançado','Equivalência de variantes','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','Duas linhas com avaliações próximas são necessariamente idênticas?',['Sim','Não'],1,'Avaliações próximas numa profundidade finita não demonstram igualdade teórica.'],
 ['Avançado','Profilaxia','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','Que pergunta ajuda a identificar profilaxia?',['O que o adversário pretende fazer?','Como mover a dama primeiro?','Qual peça tem maior valor?'],0,'Antecipe planos e ameaças adversárias antes de escolher seu próprio plano.']
];
// Avoid confusing a free capture with a fork: a concrete, verified example.
extraLessons[7]=['Intermediário','Garfo de cavalo','4k3/8/3q4/8/5N2/8/8/4K3 w - - 0 1','Qual lance dá xeque e ataca a dama em d6?',['Nd5','Ng6','Ne6'],1,'Ng6+ não é xeque ao rei em e8; procure um garfo geometricamente antes de afirmar a ameaça.'];
extraLessons[7]=['Intermediário','Garfo de cavalo','4k3/8/3q4/8/5N2/8/8/4K3 w - - 0 1','Qual casa um cavalo em f4 pode atacar diretamente?',['d5','f5','e8'],0,'De f4 o cavalo ataca d3, d5, e2, e6, g2, g6, h3 e h5. Um garfo exige dois alvos atacados simultaneamente.'];
const classicGames=[
 {title:'Imortal (1851)',white:'Adolf Anderssen',black:'Lionel Kieseritzky',year:'1851',theme:'Ataque ao rei e coordenação',source:'https://en.wikipedia.org/wiki/Immortal_Game',moves:'1. e4 e5 2. f4 exf4 3. Bc4 Qh4+ 4. Kf1 b5 5. Bxb5 Nf6 6. Nf3 Qh6 7. d3 Nh5 8. Nh4 Qg5 9. Nf5 c6 10. g4 Nf6 11. Rg1 cxb5 12. h4 Qg6 13. h5 Qg5 14. Qf3 Ng8 15. Bxf4 Qf6 16. Nc3 Bc5 17. Nd5 Qxb2 18. Bd6 Bxg1 19. e5 Qxa1+ 20. Ke2 Na6 21. Nxg7+ Kd8 22. Qf6+ Nxf6 23. Be7# 1-0',notes:{5:'O bispo captura b5 enquanto a dama preta está exposta a tempos de desenvolvimento.',15:'O bispo chega a f4 com ataque à dama; observe o ganho de tempo.',18:'Bd6 aumenta a pressão sobre a defesa do rei preto. Há diferentes registros históricos da ordem de alguns lances.',21:'O cavalo dá xeque e obriga o rei a se mover.',22:'Qf6+ oferece a dama para desviar o cavalo.',23:'O bispo dá mate com o auxílio dos cavalos.'}},
 {title:'Sempre-Viva (1852)',white:'Adolf Anderssen',black:'Jean Dufresne',year:'1852',theme:'Desenvolvimento e combinação',source:'https://www.chessage.com/famous-games/evergreen-game',moves:'1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. c3 Ba5 6. d4 exd4 7. O-O d3 8. Qb3 Qf6 9. e5 Qg6 10. Re1 Nge7 11. Ba3 b5 12. Qxb5 Rb8 13. Qa4 Bb6 14. Nbd2 Bb7 15. Ne4 Qf5 16. Bxd3 Qh5 17. Nf6+ gxf6 18. exf6 Rg8 19. Rad1 Qxf3 20. Rxe7+ Nxe7 21. Qxd7+ Kxd7 22. Bf5+ Ke8 23. Bd7+ Kf8 24. Bxe7# 1-0',notes:{4:'O gambito Evans troca um peão por tempos e espaço central.',7:'O roque coloca o rei branco em segurança e aproxima a torre do centro.',17:'O salto do cavalo força uma decisão sobre a estrutura em torno do rei.',19:'Rad1 coloca a segunda torre na coluna d e prepara uma combinação concreta.',21:'O sacrifício de dama atrai o rei para d7.',22:'Xeque duplo: o rei precisa mover-se.',24:'O bispo conclui a sequência de mate.'}},
 {title:'Réti–Tartakower (1910)',white:'Richard Réti',black:'Savielly Tartakower',year:'1910',theme:'Xeque duplo e mate',source:'https://chess-console.com/classics/reti-tartakower-1910',moves:'1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nf6 5. Qd3 e5 6. dxe5 Qa5+ 7. Bd2 Qxe5 8. O-O-O Nxe4 9. Qd8+ Kxd8 10. Bg5+ Kc7 11. Bd8# 1-0',notes:{8:'O roque grande ativa a torre na coluna d. O cavalo preto captura e4.',9:'Qd8+ atrai o rei preto para a coluna d.',10:'Bg5+ dá xeque descoberto pela torre e simultaneamente pelo bispo.',11:'Bd8# encerra a combinação na linha tradicional.'}}
];
function classicPGN(g){return '[Event "'+g.title+'"]\n[White "'+g.white+'"]\n[Black "'+g.black+'"]\n[Date "'+g.year+'.??.??"]\n[Result "1-0"]\n\n'+g.moves}
function unifiedStudySearch(academy,query,lessons=[],games=[]){
 const norm=x=>String(x??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase(),q=norm(query.trim()),matches=x=>norm(x).includes(q),rows=[];
 for(const [i,l] of lessons.entries())if(matches(l.join(' ')))rows.push({type:'lesson',id:i,label:l[0]+' · '+l[1]});
 for(const [i,g] of games.entries())if(matches([g.title,g.white,g.black,g.theme,g.year].join(' ')))rows.push({type:'classic',id:i,label:g.title+' · '+g.theme});
 for(const [i,g] of (academy.repertoire||[]).entries())if(matches(g.name+' '+g.moves.join(' ')))rows.push({type:'repertoire',id:i,label:g.name});
 for(const [i,e] of (academy.errors||[]).entries())if(matches([e.label,e.source,e.fen,(e.solution||[]).join(' ')].join(' ')))rows.push({type:'error',id:i,label:e.label||'Posição crítica'});
 for(const [i,g] of (academy.games||[]).entries())if(matches([g.white,g.black,g.result,(g.moves||[]).join(' ')].join(' ')))rows.push({type:'game',id:i,label:(g.white||'Brancas')+' × '+(g.black||'Pretas')});
 return rows.slice(0,100);
}

function ratingHistory(history,limit=0,now=Date.now()){
 const rows=history.filter(x=>x.rated!==false&&Number.isFinite(x.ratingAfter)).map((x,i)=>({index:i+1,rating:x.ratingAfter,before:Number.isFinite(x.ratingBefore)?x.ratingBefore:null,time:Number.isFinite(Date.parse(x.time))?x.time:null,ok:!!x.ok,puzzleRating:Number.isFinite(x.puzzle?.rating)?x.puzzle.rating:null,seconds:Number.isFinite(x.seconds)?x.seconds:null}));
 if(limit==='7d'||limit==='30d'){const cutoff=now-(limit==='7d'?7:30)*DAY;return rows.filter(x=>x.time&&Date.parse(x.time)>=cutoff)}
 return Number(limit)>0?rows.slice(-Number(limit)):rows;
}
root.Training={setup,update,due,range,elo,ratedAttempt,summary,estimate,reviewClasses,expectedScore,reviewClassification,parseReviewPGN,ratingHistory,gameAccuracy,reviewMotifs,parseStudyTree,exportStudyTree,strategicFeatures,strategicChanges,recentThemeStats,studyCalendar,splitPGNGames,candidateFeedback,extraLessons,classicGames,classicPGN,unifiedStudySearch};if(typeof module!=='undefined')module.exports=root.Training;
})(typeof window!=='undefined'?window:globalThis);
