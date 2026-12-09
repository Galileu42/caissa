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

function goalSummary(days,goal){
 const target=goal*60,completed=days.filter(x=>x.seconds>=target).length;
 let i=days.length-1,streak=0;
 if(i>=0&&days[i].seconds<target)i--;
 for(;i>=0&&days[i].seconds>=target;i--)streak++;
 return {completed,streak,remaining:Math.max(0,target-(days.at(-1)?.seconds||0))};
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
 ['Intermediário','Garfo de cavalo','4k3/7q/8/3N4/8/8/8/4K3 w - - 0 1','Qual lance dá xeque e ataca a dama em h7?',['Nf6+','Nb6','Ne3'],0,'Nf6+ ataca simultaneamente o rei em e8 e a dama em h7. Verifique a resposta forçada antes de capturar.'],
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
const classicGames=[
 {title:'Imortal (1851)',white:'Adolf Anderssen',black:'Lionel Kieseritzky',year:'1851',theme:'Ataque ao rei e coordenação',source:'https://en.wikipedia.org/wiki/Immortal_Game',moves:'1. e4 e5 2. f4 exf4 3. Bc4 Qh4+ 4. Kf1 b5 5. Bxb5 Nf6 6. Nf3 Qh6 7. d3 Nh5 8. Nh4 Qg5 9. Nf5 c6 10. g4 Nf6 11. Rg1 cxb5 12. h4 Qg6 13. h5 Qg5 14. Qf3 Ng8 15. Bxf4 Qf6 16. Nc3 Bc5 17. Nd5 Qxb2 18. Bd6 Bxg1 19. e5 Qxa1+ 20. Ke2 Na6 21. Nxg7+ Kd8 22. Qf6+ Nxf6 23. Be7# 1-0',notes:{5:'O bispo captura b5 enquanto a dama preta está exposta a tempos de desenvolvimento.',15:'O bispo chega a f4 com ataque à dama; observe o ganho de tempo.',18:'Bd6 aumenta a pressão sobre a defesa do rei preto. Há diferentes registros históricos da ordem de alguns lances.',21:'O cavalo dá xeque e obriga o rei a se mover.',22:'Qf6+ oferece a dama para desviar o cavalo.',23:'O bispo dá mate com o auxílio dos cavalos.'}},
 {title:'Sempre-Viva (1852)',white:'Adolf Anderssen',black:'Jean Dufresne',year:'1852',theme:'Desenvolvimento e combinação',source:'https://www.chessage.com/famous-games/evergreen-game',moves:'1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. c3 Ba5 6. d4 exd4 7. O-O d3 8. Qb3 Qf6 9. e5 Qg6 10. Re1 Nge7 11. Ba3 b5 12. Qxb5 Rb8 13. Qa4 Bb6 14. Nbd2 Bb7 15. Ne4 Qf5 16. Bxd3 Qh5 17. Nf6+ gxf6 18. exf6 Rg8 19. Rad1 Qxf3 20. Rxe7+ Nxe7 21. Qxd7+ Kxd7 22. Bf5+ Ke8 23. Bd7+ Kf8 24. Bxe7# 1-0',notes:{4:'O gambito Evans troca um peão por tempos e espaço central.',7:'O roque coloca o rei branco em segurança e aproxima a torre do centro.',17:'O salto do cavalo força uma decisão sobre a estrutura em torno do rei.',19:'Rad1 coloca a segunda torre na coluna d e prepara uma combinação concreta.',21:'O sacrifício de dama atrai o rei para d7.',22:'Xeque duplo: o rei precisa mover-se.',24:'O bispo conclui a sequência de mate.'}},
 {title:'Réti–Tartakower (1910)',white:'Richard Réti',black:'Savielly Tartakower',year:'1910',theme:'Xeque duplo e mate',source:'https://chess-console.com/classics/reti-tartakower-1910',moves:'1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nf6 5. Qd3 e5 6. dxe5 Qa5+ 7. Bd2 Qxe5 8. O-O-O Nxe4 9. Qd8+ Kxd8 10. Bg5+ Kc7 11. Bd8# 1-0',notes:{8:'O roque grande ativa a torre na coluna d. O cavalo preto captura e4.',9:'Qd8+ atrai o rei preto para a coluna d.',10:'Bg5+ dá xeque descoberto pela torre e simultaneamente pelo bispo.',11:'Bd8# encerra a combinação na linha tradicional.'}}
];
function classicPGN(g){return '[Event "'+g.title+'"]\n[White "'+g.white+'"]\n[Black "'+g.black+'"]\n[Date "'+g.year+'.??.??"]\n[Result "1-0"]\n\n'+g.moves}
function unifiedStudySearch(academy,query,lessons=[],games=[],profile={}){
 const norm=x=>String(x??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase(),q=norm(query.trim()),matches=x=>norm(x).includes(q),rows=[];
 for(const [i,l] of lessons.entries())if(matches(l.join(' ')))rows.push({type:'lesson',id:i,label:l[0]+' · '+l[1]});
 for(const [i,g] of games.entries())if(matches([g.title,g.white,g.black,g.theme,g.year].join(' ')))rows.push({type:'classic',id:i,label:g.title+' · '+g.theme});
 for(const [i,g] of (academy.repertoire||[]).entries())if(matches(g.name+' '+g.moves.join(' ')))rows.push({type:'repertoire',id:i,label:g.name});
 for(const [i,e] of (academy.errors||[]).entries())if(matches([e.label,e.source,e.fen,(e.solution||[]).join(' ')].join(' ')))rows.push({type:'error',id:i,label:e.label||'Posição crítica'});
 for(const [i,g] of (academy.games||[]).entries())if(matches([g.white,g.black,g.result,(g.moves||[]).join(' ')].join(' ')))rows.push({type:'game',id:i,label:(g.white||'Brancas')+' × '+(g.black||'Pretas')});
 const puzzles=new Map();for(const p of [...Object.values(profile.favorites||{}),...(academy.wood||[]),...Object.values(profile.rushErrors||{})])if(p?.id)puzzles.set(p.id,p);for(let i=(profile.history||[]).length-1;i>=0;i--){const p=profile.history[i]?.puzzle;if(p?.id&&!puzzles.has(p.id))puzzles.set(p.id,p);if(puzzles.size>=10000)break}for(const p of puzzles.values()){if(matches([p.id,p.themes,p.rating,p.fen].join(' ')))rows.push({type:'puzzle',id:p.id,label:p.id+' · '+p.rating+' · '+p.themes,puzzle:p});if(rows.length>=100)break}
 if(academy.studyPGN&&matches(academy.studyPGN))rows.unshift({type:'study',id:0,label:'Último estudo PGN salvo'});
 return rows.slice(0,100);
}

function ratingHistory(history,limit=0,now=Date.now()){
 const rows=history.filter(x=>x.rated!==false&&Number.isFinite(x.ratingAfter)).map((x,i)=>({index:i+1,rating:x.ratingAfter,before:Number.isFinite(x.ratingBefore)?x.ratingBefore:null,time:Number.isFinite(Date.parse(x.time))?x.time:null,ok:!!x.ok,puzzleRating:Number.isFinite(x.puzzle?.rating)?x.puzzle.rating:null,seconds:Number.isFinite(x.seconds)?x.seconds:null}));
 if(limit==='7d'||limit==='30d'){const cutoff=now-(limit==='7d'?7:30)*DAY;return rows.filter(x=>x.time&&Date.parse(x.time)>=cutoff)}
 return Number(limit)>0?rows.slice(-Number(limit)):rows;
}
root.Training={setup,update,due,range,elo,ratedAttempt,summary,estimate,reviewClasses,expectedScore,reviewClassification,parseReviewPGN,ratingHistory,gameAccuracy,reviewMotifs,parseStudyTree,exportStudyTree,strategicFeatures,strategicChanges,recentThemeStats,studyCalendar,goalSummary,splitPGNGames,candidateFeedback,extraLessons,classicGames,classicPGN,unifiedStudySearch};if(typeof module!=='undefined')module.exports=root.Training;
})(typeof window!=='undefined'?window:globalThis);

// Academy Lab: isolated extension using existing chess, profile and review interfaces.
globalThis.CaissaLab=function academyLab(){
 const d=()=>academyData(),prefs=()=>{const a=d();if(!a.lab||typeof a.lab!=='object'||Array.isArray(a.lab))a.lab={};return a.lab};
 const button=(label,fn)=>{const b=el('button',label);b.type='button';b.onclick=fn;return b};
 const section=el('div','','panel');section.id='academyLab';section.hidden=true;
 section.innerHTML='<h2>Laboratório de treinamento</h2><p class="muted">Método de decisão, aulas progressivas, visualização e partidas-modelo.</p><div class="section-tabs" id="labTabs"></div><div id="labBody"></div><p id="labStatus" role="status" class="muted"></p>';
 academyPage.append(section);academyTabs.push(['academyLab','Laboratório']);const tab=button('Laboratório',()=>academyTab('academyLab'));tab.dataset.tab='academyLab';tab.setAttribute('aria-pressed','false');$('academyTabs').append(tab);
 const body=$('labBody'),status=$('labStatus');let labEpoch=0,mode='courses',labBusy=false,labRequest=null;
 const text=(v,cls='')=>el('p',v,cls);
 function cancel(){labEpoch++;if(labRequest)reviewCancelRequest(labRequest)}
 function layout(name){cancel();mode=name;body.replaceChildren();status.textContent='';for(const b of $('labTabs').children)b.setAttribute('aria-pressed',String(b.dataset.lab===name))}
 function addTab(name,label,fn){const b=button(label,fn);b.dataset.lab=name;$('labTabs').append(b)}
 function boxBoard(id){const b=el('div','','board lab-board');b.id=id;return b}
 function recordLab(kind,ok,seconds){const a=d();a.drills.push({kind,ok,time:new Date().toISOString(),seconds:Math.max(0,seconds)});a.drills=a.drills.slice(-500);save()}
 function input(placeholder){const i=el('input');i.placeholder=placeholder;i.autocomplete='off';return i}
 function select(options){const x=el('select');for(const [v,label] of options){const o=el('option',label);o.value=v;x.append(o)}return x}
 function label(name,node){const x=el('label',name);x.append(node);return x}
 function legalMove(p,str){const raw=str.trim().replace(/0/g,'O').replace(/[+#?!]+$/g,'');return C.legal(p).find(m=>C.key(m)===raw.toLowerCase()||C.san(p,m).replace(/[+#?!]+$/g,'')===raw)}
 const lessons=[
 ['Fundamentos','Centralização','4k3/8/8/8/3N4/8/8/4K3 w - - 0 1','Quantas casas o cavalo em d4 controla?',['2','4','8'],2,'O cavalo ataca oito casas a partir de d4. Nos cantos, apenas duas.'],
 ['Fundamentos','Defesa de peças','4k3/8/8/8/3P4/2P5/8/4K3 w - - 0 1','Qual peão protege d4?',['c3','d4','Nenhum'],0,'Peões brancos atacam diagonalmente para a oitava fileira.'],
 ['Fundamentos','Mate de uma jogada','7k/8/5KQ1/8/8/8/8/8 w - - 0 1','Qual lance dá mate?',['Qg7#','Qh6+','Kf7'],0,'Qg7 é protegido pelo rei de f6 e cobre h8, h7 e g8.'],
 ['Intermediário','Colunas abertas','4k3/8/8/8/8/8/3P4/R3K3 w - - 0 1','Onde a torre tem uma coluna aberta?',['a','d','Nenhuma'],0,'Uma coluna aberta não contém peões de nenhuma cor.'],
 ['Intermediário','Peão passado','8/4k3/8/8/3P4/8/4K3/8 w - - 0 1','O peão de d4 é passado?',['Sim','Não'],0,'Não há peões adversários à frente na própria coluna ou nas colunas vizinhas.'],
 ['Intermediário','Estrutura de peões','4k3/8/8/8/3P4/3P4/8/4K3 w - - 0 1','Como são chamados os peões brancos na mesma coluna?',['Conectados','Dobrados','Bloqueados pelo adversário'],1,'Peões na mesma coluna são dobrados. Avalie também atividade e alvos, não apenas a estrutura.'],
 ['Avançado','Análise de candidatos','4k3/8/8/3q4/8/5N2/8/4K3 w - - 0 1','Por que uma captura de dama precisa ser verificada?',['Capturas são sempre melhores','É necessário calcular a resposta e a legalidade','A dama nunca pode ser capturada'],1,'Compare xeques, capturas e ameaças, calcule a melhor resposta e verifique a segurança do rei.'],
 ['Avançado','Rei ativo no final','8/4k3/8/4K3/4P3/8/8/8 w - - 0 1','O que precisa ser calculado num final de peões?',['Somente material','Oposição, tempos e casas-chave','Somente desenvolvimento'],1,'Um único tempo pode mudar vitória para empate. A posição concreta exige cálculo.'],
 ['Avançado','Regra dos 50 lances','7k/8/5K2/8/8/8/8/3Q4 w - - 0 1','O que significa DTZ numa tablebase?',['Distância até xeque-mate','Distância até zerar o contador','Número de peças restantes'],1,'DTZ é a distância em meios-lances até um lance que zera o contador; não equivale a DTM.']
 ];
 lessons.push(...reviewModel.extraLessons);
 function courses(){layout('courses');const a=prefs();if(!a.lessons)a.lessons={};body.append(text('Trilha de '+lessons.length+' aulas · '+Object.values(a.lessons).filter(Boolean).length+' concluídas. Estude os conceitos, responda às questões e revise os erros.'));const filter=select([['all','Todos os níveis'],['Fundamentos','Fundamentos'],['Intermediário','Intermediário'],['Avançado','Avançado'],['pending','Não concluídas']]),list=el('div','','lab-grid');function render(){list.replaceChildren();for(let i=0;i<lessons.length;i++){const l=lessons[i];if(filter.value==='pending'&&a.lessons[i]||!['all','pending',l[0]].includes(filter.value))continue;const b=button(l[0]+' · '+l[1]+(a.lessons[i]?' ✓':''),()=>lesson(i));list.append(b)}}filter.onchange=render;body.append(filter,list);render()}
 function lesson(i){layout('courses');const l=lessons[i],start=performance.now(),board=boxBoard('labLessonBoard');body.append(button('Voltar às aulas',courses),el('h3',l[0]+' · '+l[1]),board,text(l[3]));academyBoard(board,C.parse(l[2]),'all');const row=el('div','','tools');let answered=false;for(const [j,v] of l[4].entries())row.append(button(v,()=>{if(answered)return;answered=true;const ok=j===l[5];if(ok){const a=prefs();a.lessons=a.lessons||{};a.lessons[i]=true}recordLab('lesson',ok,(performance.now()-start)/1000);status.textContent=(ok?'Correto! ':'Revise o conceito. ')+l[6];for(const b of row.children)b.disabled=true;body.append(button(i+1<lessons.length?'Próxima aula':'Voltar às aulas',i+1<lessons.length?()=>lesson(i+1):courses))}));body.append(row)}
 function coordinates(){layout('coordinates');const grid=boxBoard('labCoordinateBoard'),score=text('0 / 0'),target=el('h3','Pressione iniciar'),orient=select([['1','Brancas'],['-1','Pretas']]),opts=el('div','','tools');opts.append(label('Perspectiva',orient));body.append(text('Encontre a casa pedida em um tabuleiro sem coordenadas. Sessão de 30 segundos.'),opts,target,score,grid);let running=false,end=0,hit=0,n=0,wanted=-1,start=0,timer;
 function next(){let x;do{x=(Math.floor(Math.random()*8)<<4)+Math.floor(Math.random()*8)}while(x===wanted);wanted=x;target.textContent='Encontre '+C.sq(wanted)}
 function finish(){if(!running)return;running=false;clearInterval(timer);target.textContent='Sessão concluída';recordLab('coordinates',hit>0&&hit/n>=.8,30);status.textContent=hit+' acertos em '+n+' tentativas; '+(n?Math.round(100*hit/n):0)+'%.'}
 function render(){grid.replaceChildren();for(let j=0;j<64;j++){const k=orient.value==='-1'?63-j:j,i=(k>>3)*16+(k&7),b=button('',()=>{if(!running||performance.now()>=end)return;hit+=+(i===wanted);n++;score.textContent=hit+' / '+n+' · '+Math.ceil((end-performance.now())/1000)+' s';next()});b.className='square '+(((i>>4)+(i&7))%2?'dark':'light');b.setAttribute('aria-label','Casa '+(j+1));grid.append(b)}}
 orient.onchange=render;render();body.append(button('Iniciar 30 s',()=>{if(running)return;start=performance.now();end=start+30000;running=true;hit=0;n=0;next();const epoch=labEpoch;timer=setInterval(()=>{if(epoch!==labEpoch){clearInterval(timer);running=false;return}if(performance.now()>=end)finish();else score.textContent=hit+' / '+n+' · '+Math.ceil((end-performance.now())/1000)+' s'},200)}))}
 let coachFen=START_FEN;
 function coach(fen=coachFen){layout('coach');coachFen=fen;const p=C.parse(fen),board=boxBoard('labCoachBoard'),answer=input('Ex.: Nf3, e4, d4'),depth=select([['12','12 · rápida'],['16','16 · equilibrada'],['20','20 · profunda'],['22','22 · máxima']]);depth.value=String($('reviewDepth').value);if(!depth.value)depth.value='16';const run=button('Comparar candidatos',async()=>{if(labBusy||reviewBusy||reviewLiveActive||analysisRunning||busy||enginePracticeSide){status.textContent='Encerre as outras buscas primeiro.';return}try{const candidates=[...new Set(answer.value.split(/[,;\s]+/).filter(Boolean).map(x=>{const m=legalMove(p,x);if(!m)throw Error('Lance ilegal: '+x);return C.key(m)}))];if(!candidates.length||candidates.length>3)throw Error('Informe de um a três lances candidatos.');labBusy=true;run.disabled=true;const epoch=labEpoch,settings={threads:Number($('reviewThreads').value),hash:Number($('reviewHash').value),engine:$('engineStatus').textContent};labRequest=reviewNewRequest();status.textContent='Avaliando posições na profundidade '+depth.value+'…';const moves=candidates.map(u=>C.legal(p).find(m=>C.key(m)===u)),positions=[p,...moves.map(m=>C.apply(p,m))],scores=await reviewBlock(positions,Number(depth.value),settings,labRequest);if(epoch!==labEpoch)return;const reference=scores[0].lines[0];result.replaceChildren(el('h3','Referência Stockfish: '+reviewLineSAN(p,reference)));for(let i=0;i<moves.length;i++){const m=moves[i],after=positions[i+1],next=scores[i+1].lines[0],r=reviewModel.candidateFeedback(reference,next);const card=el('div','','lab-result');card.append(el('strong',C.san(p,m)+' · '+r.label),text('Perda estimada: '+Math.round(r.loss*100)+' pontos percentuais. Resposta: '+(reviewLineSAN(after,next)||'posição terminal')+'.'),...reviewModel.reviewMotifs(C,p,m).concat(reviewModel.strategicChanges(C,p,after)).map(v=>text(v)));result.append(card)}recordLab('candidate',moves.some((m,i)=>reviewModel.candidateFeedback(reference,scores[i+1].lines[0]).acceptable),0);status.textContent='Comparação concluída. A equivalência é aproximada, não prova de unicidade.'}catch(e){status.textContent=e.message}finally{labBusy=false;labRequest=null;run.disabled=false}});
 const result=el('div');body.append(text('Liste xeques, capturas e ameaças. Escolha até três lances legais antes de consultar o motor. O treinador compara expectativas de resultado e mostra a melhor resposta encontrada.'),board,label('Candidatos separados por vírgula',answer),label('Profundidade',depth),run,button('Cancelar busca',()=>{cancel();status.textContent='Busca cancelada.'}),result);academyBoard(board,p,'all')}
 const opera='[Event "Paris Opera"]\n[White "Paul Morphy"]\n[Black "Duke Karl / Count Isouard"]\n[Date "1858.??.??"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0';
 const notes={6:'A pressão sobre f7 ilustra desenvolvimento com ameaça.',8:'Morphy prioriza mobilizar peças em vez de capturar material imediatamente.',12:'Roque grande coloca a torre na coluna d.',13:'A troca abre caminho para a segunda torre.',16:'Sacrifício de dama desvia o cavalo e permite o mate na oitava fileira.'};
 const catalog=[{title:'Ópera (1858)',white:'Paul Morphy',black:'Duke Karl / Count Isouard',year:'1858',theme:'Desenvolvimento e ataque',pgn:opera,notes},...reviewModel.classicGames.map(g=>({...g,pgn:reviewModel.classicPGN(g)}))];let masterRaw=opera;
 function master(raw=masterRaw){layout('master');masterRaw=raw;let game;try{game=reviewModel.parseReviewPGN(raw,C,START_FEN)}catch(e){status.textContent=e.message;return}const board=boxBoard('labMasterBoard'),guess=input('SAN ou UCI'),headline=el('h3',''),rawInput=el('textarea');rawInput.rows=3;rawInput.value=raw;let index=0,hit=0,total=0,start=performance.now(),finished=false;
 function render(){const p=game.positions[index];academyBoard(board,p,'all');headline.textContent=index>=game.moves.length?'Partida concluída · '+hit+'/'+total:game.moves[index].number+'. '+(p.t===1?'Brancas':'Pretas')+' a jogar · '+hit+'/'+total;guess.disabled=index>=game.moves.length;check.disabled=guess.disabled;reveal.disabled=guess.disabled}
 function step(revealOnly){if(index>=game.moves.length||finished)return;const p=game.positions[index],m=legalMove(p,guess.value),expected=game.moves[index];if(!revealOnly&&!m){status.textContent='Informe um lance legal.';return}const ok=!revealOnly&&C.key(m)===expected.uci;hit+=+ok;total++;const model=catalog.find(g=>g.pgn===raw),comment=p.t===1?model?.notes?.[expected.number]||'':'';status.textContent=(ok?'Você encontrou o lance! ':'Lance da partida: '+expected.san+'. ')+comment;index++;guess.value='';render();if(index===game.moves.length){finished=true;recordLab('master',hit/total>=.7,(performance.now()-start)/1000)}}
 const check=button('Conferir',()=>step(false)),reveal=button('Revelar lance',()=>step(true));body.append(text((game.tags.White||'Brancas')+' × '+(game.tags.Black||'Pretas')+' · '+(game.tags.Event||'Estudo')),text('Adivinhe o lance jogado na partida. A referência histórica não é necessariamente o único melhor lance.'),headline,board,guess,check,reveal,el('h3','Carregar outra partida'),rawInput,button('Usar PGN informado',()=>master(rawInput.value)),button('Partida da Ópera (1858)',()=>master(opera)),el('h3','Coleção comentada'));for(const g of catalog){const row=el('div','','lab-result');row.append(el('strong',g.title),text(g.white+' × '+g.black+' · '+g.theme),button('Estudar '+g.title,()=>master(g.pgn)),button('Revisar '+g.title,()=>{if(reviewBusy)return;$('reviewPGN').value=g.pgn;reviewModeSet('game');showPage('review');$('reviewRun').click()}));if(g.source){const link=el('a','Referência histórica');link.href=g.source;link.target='_blank';link.rel='noreferrer';row.append(link)}body.append(row)}render()}
 function blind(){layout('blind');const b=button('Jogar às cegas contra Stockfish',()=>{try{if(labBusy)throw Error('Encerre a busca primeiro.');$('practiceEval').checked=false;$('autoAnalyze').checked=false;academyPlayFen(START_FEN);setBlind(true);blindTools.hidden=false;feedback('Treino às cegas: informe os lances em SAN/UCI.')}catch(e){status.textContent=e.message}});body.append(text('Tabuleiro vazio durante a partida. Use notação SAN ou UCI para jogar; o motor informa sua última resposta. A opção revelar permite conferir a posição.'),b)}
 const blindTools=el('div','','tools');blindTools.hidden=true;function setBlind(hide){document.body.classList.toggle('lab-blind',hide);$('board').inert=hide}function clearBlind(){setBlind(false);blindTools.hidden=true}const blindMove=input('Lance SAN/UCI'),blindReport=text('');blindTools.append(blindMove,button('Jogar',()=>{if(!enginePracticeSide||busy||state.t!==enginePracticeSide)return;const m=legalMove(state,blindMove.value);if(!m){blindReport.textContent='Lance ilegal.';return}blindMove.value='';analysisPlay(m)}),button('Revelar / ocultar',()=>setBlind(!document.body.classList.contains('lab-blind'))),blindReport);$('analysisTools').after(blindTools);
 const blindPlay=analysisPlay;analysisPlay=function(m){if(!blindTools.hidden)blindReport.textContent=(state.t===1?'Brancas: ':'Pretas: ')+C.san(state,m);blindPlay(m)};
 const blindLoad=load;load=function(i){clearBlind();blindLoad(i)};const blindReset=resetAnalysis;resetAnalysis=function(){clearBlind();blindReset()};const blindStop=stopEnginePractice;stopEnginePractice=function(){clearBlind();blindStop()};const blindExit=$('analysisExit').onclick;$('analysisExit').onclick=()=>{clearBlind();blindExit()};
 // Persistent, searchable PGN library.
 let libraryOffset=0,libraryEpoch=0;
 function library(initialQuery=''){layout('library');libraryOffset=0;const file=el('input');file.type='file';file.accept='.pgn,.txt';const folder=input('Nome da pasta'),search=input('Jogador, evento, abertura ou texto PGN'),filter=select([['','Todas as pastas']]),list=el('div'),page=text('');folder.value='Geral';search.value=initialQuery;let importing=false;
 async function query(reset=true){if(reset)libraryOffset=0;const epoch=++libraryEpoch;try{const r=await api('/api/library/games?'+new URLSearchParams({q:search.value,folder:filter.value,offset:libraryOffset,limit:30}));if(epoch!==libraryEpoch||mode!=='library')return;const old=filter.value;filter.replaceChildren(...[['','Todas as pastas'],...r.folders.map(f=>[f,f])].map(([v,l])=>{const o=el('option',l);o.value=v;return o}));filter.value=old;list.replaceChildren();page.textContent=r.total+' partidas · '+(r.total?libraryOffset+1:0)+'–'+Math.min(libraryOffset+30,r.total);prev.disabled=libraryOffset===0;next.disabled=libraryOffset+30>=r.total;for(const g of r.rows){const row=el('div','','lab-result');row.append(el('strong',(g.white||'?')+' × '+(g.black||'?')+' · '+g.result),text(g.folder+' · '+g.event+' · '+g.date,'muted'),button('Revisar',async()=>{try{if(reviewBusy)throw Error('Encerre a revisão atual');const x=await api('/api/library/game?id='+g.id);$('reviewPGN').value=x.pgn;reviewModeSet('game');showPage('review');$('reviewRun').click()}catch(e){status.textContent=e.message}}),button('Adivinhar lances',async()=>{try{const x=await api('/api/library/game?id='+g.id);master(x.pgn)}catch(e){status.textContent=e.message}}));list.append(row)}}catch(e){status.textContent=e.message}}
 const prev=button('Anterior',()=>{libraryOffset=Math.max(0,libraryOffset-30);query(false)}),next=button('Próxima',()=>{libraryOffset+=30;query(false)}),imp=button('Importar PGN',async()=>{if(importing)return;try{const f=file.files[0];if(!f||f.size>40*1024*1024)throw Error('Selecione um PGN de até 40 MiB');importing=true;imp.disabled=true;const parts=reviewModel.splitPGNGames(await f.text()),batch=[];let added=0,invalid=0,processed=0,bytes=0;async function flush(){if(!batch.length)return;const r=await api('/api/library/import',{folder:folder.value.trim()||'Geral',games:batch.splice(0)});added+=r.added;bytes=0}for(const raw of parts){try{const g=reviewModel.parseReviewPGN(raw,C,START_FEN);if(!g.moves.length)throw Error('Sem lances');if(bytes+raw.length*4>4*1024*1024||batch.length===100)await flush();batch.push({pgn:raw,white:(g.tags.White||'').slice(0,200),black:(g.tags.Black||'').slice(0,200),event:(g.tags.Event||'').slice(0,200),date:(g.tags.Date||'').slice(0,200),result:(g.tags.Result||raw.match(/(1-0|0-1|1\/2-1\/2|\*)\s*$/)?.[1]||'*').slice(0,200)});bytes+=raw.length*4}catch(e){invalid++}processed++;if(processed%100===0){status.textContent='Importadas '+added+' · lidas '+processed+'/'+parts.length;await new Promise(r=>setTimeout(r,0))}}await flush();status.textContent=added+' partidas novas · '+invalid+' inválidas · duplicatas ignoradas na mesma pasta.';query()}catch(e){status.textContent=e.message}finally{importing=false;imp.disabled=false}});
 body.append(text('Importe coleções de até 10.000 partidas por arquivo (40 MiB). Os dados ficam em SQLite, sem inflar o perfil.'),label('Arquivo',file),label('Pasta',folder),imp,el('h3','Busca na biblioteca'),search,filter,button('Buscar',()=>query()),page,prev,next,list);search.onkeydown=e=>{if(e.key==='Enter')query()};filter.onchange=()=>query();query()}
 // Repertoire branches: PGN tree leaves become individual scheduled lines.
 function repertoire(){layout('repertoire');const name=input('Nome do repertório'),side=select([['1','Brancas'],['-1','Pretas']]),pgn=el('textarea');pgn.rows=4;const list=el('div');function render(){list.replaceChildren();for(const r of d().repertoire.slice().sort((a,b)=>(a.due||0)-(b.due||0))){list.append(button(r.name+' · '+(r.due>Date.now()?'agendada':'pendente'),()=>academyOpeningTrain(r)))}}
 body.append(text('Importe ramificações PGN. Cada folha se torna uma linha independente com revisão espaçada. Até 100 linhas por perfil.'),name,side,pgn,button('Importar ramificações',()=>{try{const tree=reviewModel.parseStudyTree(pgn.value,C,START_FEN);if(tree.root.fen!==START_FEN)throw Error('Comece da posição inicial');const branches=[];function visit(n,seq){if(!n.children.length){if(seq.length)branches.push(seq);return}for(const x of n.children)visit(x,[...seq,x.uci])}visit(tree.root,[]);const a=d();if(!name.value.trim()||!branches.length||a.repertoire.length+branches.length>100)throw Error('Nome, linhas legais e limite de 100 necessários');for(const [i,moves] of branches.entries())a.repertoire.push({id:Date.now()+'-'+i,name:name.value.trim().slice(0,60)+' · '+(i+1),side:Number(side.value),moves,due:0,streak:0});save();render();status.textContent=branches.length+' linhas importadas.'}catch(e){status.textContent=e.message}}),button('Revisar linha pendente',()=>{const r=d().repertoire.filter(x=>!x.due||x.due<=Date.now()).sort((a,b)=>(a.due||0)-(b.due||0))[0];if(r)academyOpeningTrain(r);else status.textContent='Nenhuma linha vencida.'}),list);render()}

 function studySearch(initial=''){layout('search');const q=input('Abertura, jogador, tema, aula, exercício…'),out=el('div');q.value=initial;let epoch=0;
 async function find(){const token=++epoch,query=q.value.trim();out.replaceChildren();if(!query){status.textContent='Digite um termo para buscar.';return}const rows=reviewModel.unifiedStudySearch(d(),query,lessons,catalog,stats);for(const r of rows){const b=button(r.type+' · '+r.label,()=>{if(r.type==='lesson')lesson(r.id);else if(r.type==='classic')master(catalog[r.id].pgn);else if(r.type==='repertoire')academyOpeningTrain(d().repertoire[r.id]);else if(r.type==='error'){const e=d().errors[r.id];academyTab('academyPractice');academyStartDrill(e.fen,e.solution,'Revise sua posição crítica.','error',{error:e})}else if(r.type==='puzzle')startSession([r.puzzle],'review');else if(r.type==='study'){if(reviewBusy)return;$('reviewPGN').value=d().studyPGN;reviewModeSet('game');showPage('review');$('studyTreeImport').click();$('studyTreeImport').closest('details').open=true}else if(r.type==='game'){const g=d().games[r.id];if(reviewBusy)return;$('reviewPGN').value=g.moves.join(' ');reviewModeSet('game');showPage('review');$('reviewRun').click()}});out.append(b)}status.textContent=rows.length+' resultados locais. Consultando biblioteca…';
 try{const found=await api('/api/library/games?'+new URLSearchParams({q:query,limit:20}));if(token!==epoch||mode!=='search')return;for(const g of found.rows)out.append(button('Biblioteca · '+(g.white||'?')+' × '+(g.black||'?'),async()=>{try{const x=await api('/api/library/game?id='+g.id);master(x.pgn)}catch(e){status.textContent=e.message}}));if(found.total>20)out.append(button('Ver todos os '+found.total+' resultados da biblioteca',()=>library(query)));status.textContent=rows.length+' estudos + '+found.total+' partidas na biblioteca.'}catch(e){if(token===epoch)status.textContent=rows.length+' estudos · biblioteca indisponível: '+e.message}}
 body.append(text('Pesquisa unificada de aulas, partidas-modelo, repertório, erros pessoais e bibliotecas PGN.'),q,button('Pesquisar',find),out);q.onkeydown=e=>{if(e.key==='Enter')find()};if(initial)find()}
 addTab('courses','Cursos',courses);addTab('coach','Treinador',()=>coach());addTab('master','Partidas-modelo',()=>master());addTab('coordinates','Coordenadas',coordinates);addTab('blind','Às cegas',blind);addTab('library','Biblioteca PGN',()=>library());addTab('repertoire','Repertório ramificado',repertoire);addTab('search','Busca global',()=>studySearch());courses();
 const coachBtn=button('Treinador: comparar candidatos',()=>{const p=reviewLivePos();if(!p)return;showPage('academy');academyTab('academyLab');coach(C.fen(p))});$('academySaveMistakes').after(coachBtn);
 // Alternative grading for personal calculation exercises; never pretend a different line is proved equivalent.
 const alt=button('Avaliar primeiro lance alternativo com Stockfish',async()=>{const x=academyDrill;if(!x||!['error','calculation'].includes(x.kind)||labBusy||reviewBusy||reviewLiveActive||busy||enginePracticeSide||analysisRunning)return;try{const p=C.parse(x.fen),m=legalMove(p,$('academyAnswer').value.trim().split(/\s+/)[0]),ref=C.legal(p).find(y=>C.key(y)===x.solution[0]);if(!m||!ref)throw Error('Informe o primeiro lance legal.');const settings={threads:Number($('reviewThreads').value),hash:Number($('reviewHash').value),engine:$('engineStatus').textContent};labBusy=true;alt.disabled=true;const q=C.apply(p,m),scores=await reviewBlock([p,q],Number($('reviewDepth').value),settings);if(academyDrill!==x)return;const r=reviewModel.candidateFeedback(scores[0].lines[0],scores[1].lines[0]);$('academyDrillResult').textContent=r.label+' · '+Math.round(r.loss*100)+' pp · resposta '+reviewLineSAN(q,scores[1].lines[0])+'. Avalia apenas o primeiro lance, não toda a linha.'}catch(e){$('academyDrillResult').textContent=e.message}finally{labBusy=false;alt.disabled=false}});$('academyCheck').after(alt);
 // Theme statistics and calendar with observed training durations.

 const analytics=el('div','','academy-dashboard');
 analytics.innerHTML='<section class="dash-panel"><header class="dash-heading"><span class="dash-icon" aria-hidden="true">▦</span><div><h3>Calendário e metas</h3><p>Acompanhe a regularidade do seu estudo e a meta diária.</p></div></header><div class="dash-calendar-layout"><div class="dash-metrics"><div class="dash-metric dash-goal"><div><label for="labGoal">Meta diária</label><small>Tempo de treino registrado por dia</small></div><select id="labGoal"><option value="15">15 min</option><option value="30">30 min</option><option value="60">60 min</option><option value="120">120 min</option></select></div><div class="dash-metric"><div><small>Hoje</small><strong id="labGoalStatus"></strong></div><progress id="labGoalProgress" aria-label="Progresso da meta de hoje"></progress><small id="labGoalRemaining"></small></div><div class="dash-metric dash-inline"><div><small>Sequência de metas</small><strong id="labGoalStreak"></strong></div><span aria-hidden="true" class="dash-icon">↗</span></div><div class="dash-metric"><div><small>Últimos 35 dias</small><strong id="labGoalDays"></strong></div><progress id="labGoalHistory" max="35" aria-label="Dias com meta atingida"></progress><small>Dias com a meta atual atingida</small></div></div><div class="dash-calendar-card"><strong id="labCalendarRange"></strong><div class="dash-weekdays" aria-hidden="true"><span>Seg</span><span>Ter</span><span>Qua</span><span>Qui</span><span>Sex</span><span>Sáb</span><span>Dom</span></div><div id="labCalendar" class="lab-calendar" aria-label="Histórico dos últimos 35 dias"></div><div class="dash-legend"><span><i data-level="0"></i>Sem registro</span><span><i data-level="1"></i>Treinou</span><span><i data-level="3"></i>Meta atingida</span><span><i class="dash-today"></i>Hoje</span></div><p id="labDayDetail" class="dash-day-detail" role="status"></p></div></div><details class="dash-help"><summary>Como o tempo é contado?</summary><p>Somamos a duração registrada de exercícios e práticas concluídas. Não é o tempo total com o aplicativo aberto. Ao mudar a meta, o calendário é recalculado usando a nova meta.</p></details></section><section class="dash-panel"><header class="dash-heading"><span class="dash-icon" aria-hidden="true">◎</span><div><h3>Pontos a melhorar</h3><p>Acertos sem ajuda nos primeiros testes de problemas distintos, nos últimos 30 dias.</p></div></header><p id="labFocusSuggestion" class="dash-focus"></p><div class="dash-sort"><label for="labThemeSort">Ordenar por</label><select id="labThemeSort"><option value="accuracy">Menor taxa de acertos</option><option value="errors">Mais erros</option><option value="attempts">Mais tentativas</option></select></div><div class="dash-theme-head" aria-hidden="true"><span>Tema</span><span>Acertos</span><span>Faixa de confiança</span><span>Tentativas</span><span>Tempo médio</span><span></span></div><div id="labWeaknesses"></div><details class="dash-help"><summary>Como interpretar os números?</summary><p>Acertos: percentual de problemas resolvidos sem erro ou ajuda. Faixa de confiança: intervalo de Wilson de 95%, uma estimativa da incerteza da taxa de acertos. Quanto menor a amostra, maior a incerteza. Tempo médio: duração dos exercícios com tempo registrado. Um problema pode ter vários temas; por isso os totais não devem ser somados. Estes dados não são Elo competitivo.</p></details><p id="labThemeMessage" role="status" class="muted"></p></section>';
 $('academySkills').after(analytics);
 let chosenDay=null,themeBusy=false;
 const dateOf=s=>new Date(s+'T12:00:00'),dateLabel=s=>dateOf(s).toLocaleDateString('pt-BR',{day:'numeric',month:'short',year:'numeric'});
 const count=(n,one,many)=>n+' '+(n===1?one:many);
 function bar(value){const wrap=el('div','','dash-bar');const fill=el('span');fill.style.width=Math.max(0,Math.min(100,value))+'%';wrap.dataset.tone=value<60?'low':value<80?'mid':'high';wrap.append(fill);return wrap}
 function renderSkillCards(){
  const icons={'Tática':'♞','Cálculo':'↗','Aberturas':'▤','Finais':'♔','Estratégia':'◇','Defesa':'⛨'};
  $('academySkills').replaceChildren(...academyMetrics().map(x=>{
   const card=el('article','','dash-skill'),head=el('div','','dash-skill-head');
   head.append(el('span',icons[x.name]||'◇','dash-icon'),el('strong',x.name));
   const value=el('strong',x.accuracy===null?'—':x.accuracy+'%','dash-skill-value');
   card.append(head,value);
   if(x.accuracy!==null)card.append(bar(x.accuracy));
   card.append(el('small',x.n?count(x.n,'tentativa','tentativas')+' · '+(x.n<10?'Amostra pequena':x.accuracy>=80?'Bom desempenho observado':'A desenvolver'):'Ainda sem dados'));
   return card;
  }));
 }
 function analyticsRender(){
  renderSkillCards();
  const goal=[15,30,60,120].includes(Number(prefs().goal))?Number(prefs().goal):30;
  const days=reviewModel.studyCalendar(stats.history,d().drills),today=days.at(-1),summary=reviewModel.goalSummary(days,goal);
  $('labGoal').value=String(goal);$('labGoalStatus').textContent=Math.floor(today.seconds/60)+' / '+goal+' min';
  $('labGoalProgress').max=goal*60;$('labGoalProgress').value=Math.min(today.seconds,goal*60);
  $('labGoalRemaining').textContent=summary.remaining===0?'Meta de hoje atingida!':'Faltam '+Math.ceil(summary.remaining/60)+' min para a meta.';
  $('labGoalStreak').textContent=count(summary.streak,'dia','dias');$('labGoalDays').textContent=summary.completed+' / '+days.length+' dias';$('labGoalHistory').value=summary.completed;
  $('labCalendarRange').textContent=dateLabel(days[0].date)+' – '+dateLabel(today.date);
  if(!days.some(x=>x.date===chosenDay))chosenDay=today.date;
  const calendar=$('labCalendar');calendar.replaceChildren();
  const offset=(dateOf(days[0].date).getDay()+6)%7;
  for(let i=0;i<offset;i++){const spacer=el('span');spacer.setAttribute('aria-hidden','true');calendar.append(spacer)}
  function pickDay(x){
   chosenDay=x.date;for(const b of calendar.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.date===chosenDay));
   $('labDayDetail').textContent=dateLabel(x.date)+' · '+count(x.attempts,'atividade','atividades')+' · '+Math.floor(x.seconds/60)+' min · '+(x.seconds>=goal*60?'Meta atingida':x.attempts?'Meta não atingida':'Sem registro');
  }
  for(const x of days){
   const b=el('button',x.date.slice(-2),'lab-day');b.type='button';b.dataset.date=x.date;b.dataset.level=x.seconds>=goal*60?'3':x.attempts>0?'1':'0';
   if(x.date===today.date)b.setAttribute('aria-current','date');
   b.setAttribute('aria-label',dateLabel(x.date)+' · '+count(x.attempts,'atividade','atividades')+' · '+Math.floor(x.seconds/60)+' min');b.onclick=()=>pickDay(x);calendar.append(b);
  }
  pickDay(days.find(x=>x.date===chosenDay));
  const all=reviewModel.recentThemeStats(stats.history),sort=$('labThemeSort').value,errors=x=>x.n-x.correct;
  const focus=all.filter(x=>x.n>=10&&errors(x)>0).sort((a,b)=>a.accuracy-b.accuracy||errors(b)-errors(a))[0];
  $('labFocusSuggestion').textContent=focus?'Foco sugerido: '+themeName(focus.theme)+' · '+errors(focus)+' erros em '+focus.n+' problemas.':all.length?'Continue treinando. Ainda não há uma amostra de 10 problemas com erros em um tema para sugerir foco.':'Resolva alguns problemas para receber um diagnóstico personalizado.';
  const rows=all.slice().sort((a,b)=>(sort==='errors'?errors(b)-errors(a):sort==='attempts'?b.n-a.n:a.accuracy-b.accuracy)||b.n-a.n).slice(0,12);
  const list=$('labWeaknesses');list.replaceChildren();
  if(!rows.length)list.append(el('p','Seus temas aparecerão aqui depois dos primeiros exercícios.','dash-empty'));
  for(const x of rows){
   const row=el('article','','dash-theme-row'),theme=el('div','','dash-theme-name'),accuracy=el('div','','dash-theme-accuracy'),interval=el('div','','dash-theme-stat'),attempts=el('div','','dash-theme-stat'),duration=el('div','','dash-theme-stat');
   theme.append(el('strong',themeName(x.theme)),el('small',x.n<10?'Amostra pequena':errors(x)===0?'Sem erros registrados':count(errors(x),'erro','erros')));
   accuracy.append(el('small','Acertos','dash-mobile-label'),el('strong',x.accuracy+'%'),bar(x.accuracy));
   interval.append(el('small','Faixa de confiança','dash-mobile-label'),el('span',x.lower+'–'+x.upper+'%'));
   attempts.append(el('small','Tentativas','dash-mobile-label'),el('span',x.correct+'/'+x.n+' certos'));
   duration.append(el('small','Tempo médio','dash-mobile-label'),el('span',x.meanSeconds===null?'—':x.meanSeconds+' s'));
   const train=button('Treinar',async()=>{if(themeBusy)return;themeBusy=true;train.disabled=true;try{$('labThemeMessage').textContent='Buscando exercícios de '+themeName(x.theme)+'…';const p=await academyPuzzles(20,[x.theme]);if($('page-academy').hidden||$('academyOverview').hidden)return;if(!p.length)throw Error('Não há exercícios desse tema na faixa atual.');startSession(p,'normal');$('labThemeMessage').textContent=''}catch(e){$('labThemeMessage').textContent=e.message}finally{themeBusy=false;train.disabled=false}});
   train.setAttribute('aria-label','Treinar '+themeName(x.theme));row.append(theme,accuracy,interval,attempts,duration,train);list.append(row);
  }
 }
 const ar=academyRender;academyRender=function(){ar();analyticsRender()};$('labGoal').onchange=()=>{prefs().goal=Number($('labGoal').value);save();analyticsRender()};$('labThemeSort').onchange=analyticsRender;
 // Token is ephemeral, transmitted to local API only on a master query, never saved in the profile.
 const token=el('input');token.type='password';token.id='labLichessToken';token.autocomplete='off';token.placeholder='Opcional · token Lichess';$('academyMasters').after(token);
 const oldMasters=$('academyMasters').onclick;$('academyMasters').onclick=async()=>{if(!token.value.trim()){await oldMasters();return}const root=$('academyMastersResult');root.textContent='Consultando Lichess Masters…';try{const g=reviewModel.parseReviewPGN($('academyExplorerLine').value,C,START_FEN),p=g.positions.at(-1),r=await api('/api/study/masters',{fen:C.fen(p),token:token.value.trim()});root.replaceChildren(el('h3',r.source+(r.opening?' · '+r.opening:'')));for(const x of r.moves||[]){const m=C.legal(p).find(y=>C.key(y)===x.uci);if(m)root.append(button(C.san(p,m)+' · '+(x.white+x.draws+x.black)+' partidas · '+x.white+' B / '+x.draws+' E / '+x.black+' P',()=>{$('academyExplorerLine').value=[...g.moves.map(x=>x.uci),x.uci].join(' ');academyExplorer();$('academyMasters').click()}))}if(!r.moves?.length)root.append(text('Nenhum lance registrado.'))}catch(e){root.textContent=e.message}};
 const stylePicker=select([['normal','Stockfish padrão'],['attack','Agressivo · prioriza xeques e capturas'],['position','Posicional · estrutura e desenvolvimento'],['defense','Defensivo · proteção e atividade do rei']]);stylePicker.id='labOpponentStyle';$('academyTournamentStatus').after(label('Estilo do adversário (experimental)',stylePicker));stylePicker.onchange=()=>{prefs().opponentStyle=stylePicker.value;save()};const defaultReply=engineReply;engineReply=async function(){
 const style=stylePicker.value;if(style==='normal'||!enginePracticeSide||!analysisMode||state.t===enginePracticeSide||!C.legal(state).length){return defaultReply()}
 const pos=state,token=++practiceToken,side=pos.t,skill=Number($('practiceLevel').value);busy=true;draw();feedback('Stockfish · selecionando resposta por estilo…');try{const r=await api('/api/analyze',{fen:C.fen(pos),depth:skill===20?18:Math.max(10,Math.min(16,8+Math.floor(skill/2))),multipv:3,skill:20});if(token!==practiceToken||state!==pos||!enginePracticeSide||!analysisMode)return;const best=r.lines?.[0];if(!best)throw Error('Sem avaliação');const f0=reviewModel.strategicFeatures(C,pos,side),eligible=r.lines.filter(x=>reviewModel.expectedScore(best)-reviewModel.expectedScore(x)<=.025+(20-skill)*.004).map(x=>({m:C.legal(pos).find(y=>C.key(y)===x.pv?.[0]),x})).filter(x=>x.m);if(!eligible.length)throw Error('Sem lance legal');function merit(x){const m=x.m,q=C.apply(pos,m),f=reviewModel.strategicFeatures(C,q,side),capture=pos.b[m[1]]!=='.'||m[3]==='ep';if(style==='attack')return 2*+capture+3*+C.checked(q)+.05*f.mobility;if(style==='position')return 2*(f.developed-f0.developed)+2*(f.passed-f0.passed)+f.openRooks-f0.openRooks-(f.isolated-f0.isolated)-(f.doubled-f0.doubled);return 2*(f.shield-f0.shield)+2*+(m[3]==='castle')}
 eligible.sort((a,b)=>merit(b)-merit(a)||reviewModel.expectedScore(b.x)-reviewModel.expectedScore(a.x));busy=false;analysisPlay(eligible[0].m);if(!practiceTerminal())feedback('Sua vez · estilo experimental, sem rating.','good')
 }catch(e){if(token===practiceToken){stopEnginePractice();draw();feedback('Treino interrompido: '+e.message,'bad')}}};
 const diagnostics=el('div','','storage-location');diagnostics.append(el('h3','Central de diagnóstico'),button('Verificar bancos e ambiente',async()=>{try{const r=await api('/api/diagnostics');diagnosticsOut.textContent=JSON.stringify(r,null,2)}catch(e){diagnosticsOut.textContent=e.message}}),button('Exportar diagnóstico',async()=>{try{exportJSON(await api('/api/diagnostics'),'caissa-diagnostico-tecnico.json')}catch(e){diagnosticsOut.textContent=e.message}}));const repairDate=select([]),repairStatus=text('');const repairRead=button('Listar cópias recuperáveis',async()=>{try{const r=await api('/api/profile/backups');repairDate.replaceChildren(...r.dates.map(x=>{const o=el('option',x);o.value=x;return o}));repairStatus.textContent=r.dates.length+' cópias disponíveis'}catch(e){repairStatus.textContent=e.message}});const repairButton=button('Restaurar cópia selecionada',async()=>{if(!repairDate.value){repairStatus.textContent='Liste e selecione uma data.';return}if(profileBusy||profilePending){repairStatus.textContent='Há gravação pendente. Exporte o progresso e feche outras janelas.';return}if(!confirm('Restaurar o perfil de '+repairDate.value+'? As alterações posteriores não estarão no perfil restaurado. O banco atual será preservado em quarentena.'))return;try{const r=await api('/api/profile/restore-backup',{date:repairDate.value,confirm:'RESTAURAR'});profileReady=false;profilePending=null;cacheProfile(false);repairStatus.textContent='Restaurado. Banco anterior em '+r.quarantine+'. Recarregue o aplicativo.';window.location.reload()}catch(e){repairStatus.textContent=e.message}});diagnostics.append(el('h3','Recuperar perfil danificado'),text('Restaura um backup para um banco novo. Fecha outras janelas antes de restaurar.'),repairRead,repairDate,repairButton,repairStatus);
 const diagnosticsOut=el('pre');diagnosticsOut.id='labDiagnostics';diagnostics.append(diagnosticsOut,el('h3','Retornar à versão anterior'),text('Feche todas as janelas e execute python launcher.py --rollback na pasta do CAISSA. A confirmação explícita preserva a biblioteca e guarda a versão atual. Só funciona se houver uma cópia anterior completa.'));$('settingsLibrary').append(diagnostics);
 // Focus mode, adjustable review layout and manual graphical annotations.
 const focus=button('Modo concentração',()=>{document.body.classList.toggle('lab-focus');focus.textContent=document.body.classList.contains('lab-focus')?'Sair do modo concentração':'Modo concentração'});$('reviewBoardHint').after(focus);document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('lab-focus');focus.textContent='Modo concentração'}});
 const reviewWidth=el('input');reviewWidth.type='range';reviewWidth.min=40;reviewWidth.max=68;reviewWidth.value=54;reviewWidth.setAttribute('aria-label','Largura do tabuleiro de revisão');$('reviewBoardHint').after(reviewWidth);reviewWidth.oninput=()=>document.documentElement.style.setProperty('--review-board-share',reviewWidth.value+'%');
 let markStart=null;const manualLayer=document.createElementNS('http://www.w3.org/2000/svg','svg');manualLayer.setAttribute('viewBox','0 0 8 8');manualLayer.id='labManualArrows';$('reviewArrows').after(manualLayer);
 function annotationKey(){const p=reviewLivePos();return p?C.fen(p):''}function getMarks(key){const rows=prefs().marks;if(!Array.isArray(rows))return [];const row=rows.find(x=>Array.isArray(x)&&x[0]===key);return Array.isArray(row?.[1])?row[1].filter(x=>Array.isArray(x)&&x.length===2&&x.every(i=>Number.isInteger(i)&&i>=0&&i<128&&!(i&0x88))).slice(0,32):[]}function putMarks(key,marks){const a=prefs();if(!Array.isArray(a.marks))a.marks=[];a.marks=a.marks.filter(x=>Array.isArray(x)&&x[0]!==key);if(marks.length)a.marks.push([key,marks]);a.marks=a.marks.slice(-300);save()}
 function renderMarks(){manualLayer.replaceChildren();const marks=getMarks(annotationKey());const point=i=>{let j=(i>>4)*8+(i&7);if(reviewFlipped)j=63-j;return [j%8+.5,Math.floor(j/8)+.5]};for(const [a,b] of marks){const [x,y]=point(a),[u,v]=point(b),ns='http://www.w3.org/2000/svg',node=document.createElementNS(ns,a===b?'circle':'path');if(a===b){node.setAttribute('cx',x);node.setAttribute('cy',y);node.setAttribute('r','.38');node.setAttribute('fill','none');node.setAttribute('stroke','#e99c42');node.setAttribute('stroke-width','.10')}else{const dx=u-x,dy=v-y,len=Math.hypot(dx,dy),tx=dx/len,ty=dy/len;node.setAttribute('d','M '+x+' '+y+' L '+(u-.22*tx)+' '+(v-.22*ty)+' M '+(u-.45*tx+.21*ty)+' '+(v-.45*ty-.21*tx)+' L '+u+' '+v+' L '+(u-.45*tx-.21*ty)+' '+(v-.45*ty+.21*tx));node.setAttribute('stroke','#e99c42');node.setAttribute('stroke-width','.12');node.setAttribute('stroke-linecap','round');node.setAttribute('fill','none')}manualLayer.append(node)}}
 const board=$('reviewBoard');board.addEventListener('contextmenu',e=>e.preventDefault());board.addEventListener('pointerdown',e=>{if(e.button!==2)return;const c=e.target.closest('.square');if(c){markStart=+c.dataset.sq;e.preventDefault()}});board.addEventListener('pointercancel',()=>{markStart=null});board.addEventListener('pointerup',e=>{if(e.button!==2||markStart===null)return;const c=e.target.closest('.square'),a=markStart;markStart=null;if(!c)return;const b=+c.dataset.sq,key=annotationKey(),marks=getMarks(key),i=marks.findIndex(x=>x[0]===a&&x[1]===b);if(i>=0)marks.splice(i,1);else if(marks.length<32)marks.push([a,b]);putMarks(key,marks);renderMarks()});$('reviewBoardHint').after(button('Limpar marcas manuais (botão direito para desenhar)',()=>{putMarks(annotationKey(),[]);renderMarks()}));
 const reviewRender=renderGameReview;renderGameReview=function(){reviewRender();renderMarks()};
 // Home shortcuts and global study search.
 const home=el('div','','panel');home.id='labHome';home.append(el('h2','Continuar estudando'),button('Plano diário',()=>{showPage('academy');academyTab('academyOverview')}),button('Laboratório',()=>{showPage('academy');academyTab('academyLab')}),button('Biblioteca e busca',()=>{showPage('academy');academyTab('academyLab');studySearch()}));const homePref=button('Ocultar atalhos iniciais',()=>{prefs().hideHome=!prefs().hideHome;homeLinks.hidden=!!prefs().hideHome;homePref.textContent=prefs().hideHome?'Mostrar atalhos iniciais':'Ocultar atalhos iniciais';save()});const homeLinks=el('div','','tools');while(home.children.length>1)homeLinks.append(home.children[1]);home.append(homeLinks,homePref);$('page-home').append(home);
 const oldShow=showPage;showPage=function(name){if(name!=='academy')cancel();oldShow(name);if(name==='train'||name==='academy'){stylePicker.value=prefs().opponentStyle||'normal';if(name==='train'&&!analysisMode)clearBlind()}if(name==='home'){homeLinks.hidden=!!prefs().hideHome;homePref.textContent=prefs().hideHome?'Mostrar atalhos iniciais':'Ocultar atalhos iniciais'}if(name!=='review'){document.body.classList.remove('lab-focus');focus.textContent='Modo concentração'}};
};

/* v1.9: presentation layer; existing engine, navigation and profile contracts stay intact. */
if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 const by=id=>document.getElementById(id), make=(tag,txt,cls)=>{const n=document.createElement(tag);if(txt)n.textContent=txt;if(cls)n.className=cls;return n};
 const guide=(id,txt)=>{const n=by(id);if(n)n.before(make('p',txt,'ux-guide'))};
 const label=(id,txt)=>{const n=by(id);if(n)n.textContent=txt};
 const heading=(parent,txt)=>{const n=by(parent)?.querySelector('h2');if(n)n.textContent=txt};
 const tabs=(id,attr,defs)=>{const n=by(id);if(!n)return;for(const b of n.querySelectorAll('button')){const d=defs[b.dataset[attr]];if(!d)continue;b.replaceChildren(make('span',d[0]),make('small',d[1]));}};
 const details=(anchor,nodes,title,id)=>{if(!anchor||!nodes.every(Boolean))return;const d=make('details','','ux-details');if(id)d.id=id;d.append(make('summary',title));anchor.before(d);for(const n of nodes)d.append(n);return d};
 tabs('academyTabs','tab',{academyOverview:['Plano diário','Organize seus estudos'],academyPractice:['Prática dirigida','Cálculo, tática e repetição'],academyOpenings:['Aberturas','Monte seu repertório'],academyEndings:['Finais','Treine posições e partidas'],academyLab:['Aulas e ferramentas','Aprenda, pratique e pesquise']});
 tabs('labTabs','lab',{courses:['Aulas','Aprenda conceitos'],coach:['Lances candidatos','Compare suas ideias'],master:['Partidas clássicas','Aprenda com exemplos'],coordinates:['Coordenadas','Reconheça as casas'],blind:['Xadrez às cegas','Treine a visualização'],library:['Biblioteca','Organize partidas PGN'],repertoire:['Importar repertório','Estude linhas de abertura'],search:['Pesquisar estudos','Encontre seu conteúdo']});
 heading('academyOverview','Seu plano de estudo');
 guide('academyMinutes','Escolha quanto tempo você tem por dia. O plano abaixo divide esse tempo entre as habilidades mais importantes.');
 const minutes=by('academyMinutes');if(minutes){for(const o of minutes.options){const value=o.value;o.value=value;o.textContent=value+' minutos';}}
 label('academyAdaptive','Treinar minha maior dificuldade');
 guide('academySkills','Com mais exercícios resolvidos, o Caissa consegue identificar melhor suas dificuldades. Os resultados abaixo são do seu treino, não de partidas oficiais.');
 const backup=by('academyBackups'),report=by('academyReport'),fs=by('academyFullscreen');
 if(report&&backup&&fs){details(report,[report,backup.parentElement,by('academyBackupStatus'),fs],'Dados, backup e tela cheia','uxAcademyData');}
 heading('academyPractice','Pratique habilidades específicas');
 guide('academyWoodSize','Método Woodpecker: resolva sempre o mesmo conjunto de problemas para reconhecer padrões com mais rapidez a cada ciclo.');
 label('academyWoodNew','Criar conjunto de exercícios');label('academyWoodStart','Repetir meus exercícios');
 guide('academyCalcVisibility','Calcule antes de tocar nas peças. Escolha se quer ver o tabuleiro completo ou treinar a visualização mental.');
 const ans=document.querySelector('label[for=academyAnswer]');if(ans)ans.textContent='Digite os lances que você calculou (ex.: Nf3 ou g1f3)';
 heading('academyOpenings','Meu repertório de aberturas');
 guide('academyOpeningName','Salve uma sequência de lances que deseja memorizar. O Caissa ajuda a revisar suas linhas no momento certo.');
 heading('academyEndings','Treine finais de partida');
 label('academySyzygyLocal','Consultar final offline (Syzygy)');label('academySyzygyOnline','Consultar final online (Syzygy)');
 guide('academyEditorSide','Monte uma posição para testar ideias, estudar finais ou jogar contra o computador.');
 heading('academyLab','Aprenda e pratique');
 const labTabs=by('labTabs');if(labTabs){const p=labTabs.previousElementSibling;if(p?.tagName==='P')p.textContent='Escolha uma atividade abaixo. Cada ferramenta trabalha uma habilidade diferente.';const desc=make('p','','ux-guide');desc.id='uxLabGuide';labTabs.after(desc);const descriptions={courses:'Escolha uma aula e responda ao desafio para aplicar o conceito.',coach:'Sugira até três lances e veja como o motor avalia suas alternativas.',master:'Estude partidas famosas ou importe sua própria partida para adivinhar os lances.',coordinates:'Identifique as casas do tabuleiro rapidamente, de ambos os lados.',blind:'Pratique a visualização de posições sem depender de todas as peças na tela.',library:'Importe e organize arquivos de partidas. Abra qualquer partida salva para analisá-la.',repertoire:'Importe linhas de abertura com variantes para memorizar e revisar.',search:'Procure aulas, partidas, repertório e outros conteúdos que você já salvou.'};const sync=()=>{const active=labTabs.querySelector('[aria-pressed=true]');desc.textContent=descriptions[active?.dataset.lab]||descriptions.courses};labTabs.addEventListener('click',sync);sync();}
 const tb=by('syzygyManager');if(tb){const title=tb.querySelector('h3'),p=tb.querySelector('p');if(title)title.textContent='Finais exatos offline (Syzygy)';if(p)p.textContent='Essas tabelas permitem consultar o resultado perfeito de finais com poucas peças. O Stockfish as usa automaticamente depois da instalação. O conjunto recomendado de 5 peças ocupa cerca de 1 GB.';const sel=by('tbPieces');if(sel)for(const o of sel.options)o.textContent=o.value==='5'?'Até 5 peças · recomendado':o.value==='4'?'Até 4 peças · menor download':'Até 3 peças · básico';label('tbInstall','Baixar tabelas de finais');}
 const live=by('liveInfinite');if(live?.parentElement)live.parentElement.title='O Stockfish continua procurando lances melhores até você parar ou trocar a posição.';
 const engine=by('engineDepth');if(engine)guide('engineDepth','Quanto maior a profundidade, mais o motor calcula. Análises profundas podem demorar.');
 const review=by('reviewDepth');if(review){const p=make('p','Escolha a profundidade da análise. Uma busca mais profunda pode levar mais tempo.','ux-guide');review.parentElement.before(p);}
 const results=by('reviewResults');if(results){const p=results.lastElementChild;if(p?.tagName==='P'&&p.textContent.includes('CAPS2'))details(p,[p],'Como a precisão e os lances são classificados');}
 const history=by('settingsUpdates')?.querySelector('.storage-location');if(history){const p=make('p','1.9.0 · Interface mais clara, navegação guiada e adaptação ao toque.');history.children[0]?.after(p);details(history,[history],'Histórico de versões');}
 const home=by('labHome');if(home){const target=by('page-home')?.querySelector('.activity-grid');if(target)target.before(home);const h=home.querySelector('h2');if(h)h.textContent='Continue seus estudos';}
 const nav=document.querySelector('.sidebar nav');if(nav)nav.setAttribute('aria-label','Navegação principal do Caissa');
});

/* Keep scroll state synchronized with the real application scroll container. */
if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 const main=document.getElementById('content');if(!main)return;
 const scrollHome=()=>{main.scrollTop=0;main.scrollLeft=0};
 const previousShow=window.showPage;
 if(typeof previousShow==='function')window.showPage=function(...args){const result=previousShow.apply(this,args);scrollHome();return result};
 const previousTab=window.selectSectionTab;
 if(typeof previousTab==='function')window.selectSectionTab=function(group,...args){const result=previousTab.call(this,group,...args);if(group!=='gallery')scrollHome();return result};
 const nav=document.querySelector('.sidebar nav');
 if(nav){for(const b of nav.querySelectorAll('[data-nav]')){const icon=b.querySelector('span');if(icon)icon.setAttribute('aria-hidden','true');if(b.dataset.nav==='settings')b.setAttribute('aria-label','Configurações');}}
 scrollHome();
});

/* CAISSA coach: facts from legal board positions and verified prefixes of engine PVs. */
(function(root){
 const T=root.Training, names={p:'peão',n:'cavalo',b:'bispo',r:'torre',q:'dama',k:'rei'},values={p:1,n:3,b:3,r:5,q:9,k:0};
 const sideName=s=>s===1?'brancas':'pretas';
 const material=(C,p,s)=>p.b.reduce((sum,x)=>sum+(x&&x!=='.'?(values[x.toLowerCase()]||0)*C.side(x)*s:0),0);
 const find=(C,p,u)=>typeof u==='string'?C.legal(p).find(m=>C.key(m)===u):null;
 function walk(C,p,pv,max=6){
  const steps=[];let current=p;
  for(const u of (Array.isArray(pv)?pv:[]).slice(0,max)){
   const m=find(C,current,u);if(!m)break;
   const victim=m[3]==='ep'?(current.t===1?'p':'P'):current.b[m[1]],piece=current.b[m[0]],san=C.san(current,m),next=C.apply(current,m);
   steps.push({uci:u,san,move:m,side:current.t,piece,victim,from:C.sq(m[0]),to:C.sq(m[1]),next});
   current=next;
  }return {steps,position:current,san:steps.map(x=>x.san).join(' ')};
 }
 function captureText(step){return step&&step.victim!=='.'&&step.victim?names[step.victim.toLowerCase()]+' em '+step.to:null}
 function positionCoach(C,pos,line){
  if(C.mate(pos))return {headline:'Xeque-mate',message:'As '+sideName(-pos.t)+' venceram: o rei não tem fuga legal.',facts:[]};
  if(!C.legal(pos).length)return {headline:'Afogamento',message:'Não há lances legais e o rei não está em xeque. A partida está empatada.',facts:[]};
  const facts=[],side=sideName(pos.t),m=material(C,pos,1);
  if(m!==0)facts.push('Material: '+sideName(m>0?1:-1)+' têm '+Math.abs(m)+' ponto(s) a mais pela contagem convencional. Isso não é a avaliação do motor.');
  if(C.checked(pos))facts.push('As '+side+' precisam responder ao xeque.');
  if(line&&Number.isFinite(line.score)){
   const p=walk(C,pos,line.pv),first=p.steps[0],capture=captureText(first);
   if(line.type==='mate'&&line.score!==0)return {headline:'Atenção ao mate',message:line.score>0?'As '+side+' têm mate em '+line.score+' segundo o motor.':'As '+sideName(-pos.t)+' têm mate forçado segundo o motor.',facts,best:p.san};
   if(first)return {headline:'Ideia da posição',message:'As '+side+' jogam. '+(capture?'O motor sugere '+first.san+' para capturar '+capture+'.':'O motor prefere '+first.san+' nesta profundidade.'),facts,best:p.san};
  }
  return {headline:'Observe a posição',message:'As '+side+' jogam. '+(C.checked(pos)?'Primeiro, responda ao xeque.':'Analise xeques, capturas e ameaças antes de escolher.'),facts};
 }
 function moveCoach(C,pos,uci,before,after,row){
  const m=find(C,pos,uci);if(!m)return null;
  const next=C.apply(pos,m),san=C.san(pos,m),facts=[],side=sideName(pos.t),enemy=sideName(-pos.t);
  const best=walk(C,pos,before?.pv),reply=walk(C,next,after?.pv),actual=walk(C,pos,[uci,...(Array.isArray(after?.pv)?after.pv:[])]);
  const bad=Boolean(row&&['blunder','mistake','miss','inaccuracy'].includes(row.kind)),good=Boolean(row&&!bad);
  const result={headline:san+(row?' · '+(T.reviewClasses[row.kind]?.[1]||'Avaliado'):''),message:'',facts,best:best.san,reply:reply.san,bestUci:best.steps[0]?.uci,replyUci:reply.steps[0]?.uci,kind:row?.kind||'pending'};
  if(C.mate(next)){result.message='Xeque-mate! O lance encerra a partida a favor das '+side+'.';return result}
  if(!C.legal(next).length){result.message='Este lance provoca afogamento: a partida termina empatada.';return result}
  if(!row||!before||!after){result.message='Lance legal. A qualidade ainda não foi avaliada pelo Stockfish.';return result}
  const step=actual.steps[0],response=reply.steps[0],cap=captureText(response);
  const equal=Math.min(best.steps.length,actual.steps.length,6);
  const netActual=equal?material(C,actual.steps[equal-1].next,pos.t):0;
  const netBest=equal?material(C,best.steps[equal-1].next,pos.t):0;
  const relative=equal>=2?netBest-netActual:0;
  const recapture=response&&cap?C.legal(response.next).some(x=>x[1]===response.move[1]&&response.next.b[x[1]]!=='.'):false;
  const movedVictim=response&&response.move[1]===m[1]&&cap;
  if(after.type==='mate'&&after.score>0&&!(before.type==='mate'&&before.score<0))result.message='O lance permite mate forçado para as '+enemy+' em '+after.score+' segundo a busca.';
  else if(before.type==='mate'&&before.score>0&&!(after.type==='mate'&&after.score<0))result.message='Deixa escapar a sequência de mate que o motor havia encontrado.';
  else if(after.type==='mate'&&after.score<0)result.message='Mantém uma sequência de mate para as '+side+' segundo o motor.';
  else if(bad&&cap&&movedVictim&&!recapture)result.message='O adversário pode capturar '+cap+' com '+response.san+', sem recaptura imediata legal.';
  else if(bad&&relative>=2)result.message='Na continuação calculada, as '+side+' ficam com '+relative+' ponto(s) de material a menos do que na melhor alternativa, após '+equal+' meios-lances.';
  else if(bad&&cap)result.message='A resposta '+response.san+' captura '+cap+'. '+(recapture?'Há possibilidade de recaptura; examine a sequência completa.':'Não há recaptura imediata legal.');
  else if(bad)result.message='O motor encontra uma alternativa melhor. Este lance reduz a expectativa estimada de resultado das '+side+'; não foi identificado um motivo tático conclusivo.';
  else if(row.forced)result.message='Era o único lance legal. A posição exigia esta resposta.';
  else if(good&&step?.victim&&step.victim!=='.'&&equal>=2&&netActual>material(C,pos,pos.t)&&!recapture)result.message='A captura de '+captureText(step)+' aumenta o saldo material na sequência calculada.';
  else if(m[3]==='castle')result.message='O roque desloca o rei e ativa a torre. O motor indica que o lance mantém a posição competitiva.';
  else if(good&&m[2])result.message='O peão é promovido a '+names[m[2]]+'. A avaliação confirma a qualidade da promoção.';
  else if(good)result.message=row.kind==='book'?'Segue uma linha do repertório local e preserva a avaliação.':row.kind==='best'?'É a primeira escolha do motor nesta profundidade.':'Preserva aproximadamente a avaliação do motor nesta profundidade.';
  if(C.checked(next))facts.push('Dá xeque: o adversário precisa responder.');
  if(step&&captureText(step))facts.push('Captura '+captureText(step)+'.');
  if(relative>=2&&equal>=2)facts.push('Comparação de material nas duas linhas: '+netBest+' contra '+netActual+' pontos, na perspectiva das '+side+'.');
  for(const x of T.reviewMotifs(C,pos,m))facts.push(x);
  for(const x of T.strategicChanges(C,pos,next))facts.push(x);
  if(Number.isFinite(row.loss)&&row.loss>=.005)facts.push('Perda estimada de resultado: '+(row.loss*100).toFixed(1)+' pontos percentuais.');
  if(Number.isFinite(before.depth)&&Number.isFinite(after.depth)&&before.depth!==after.depth&&before.depth&&after.depth)facts.push('Buscas em profundidades diferentes: compare com cautela.');
  return result;
 }
 T.positionCoach=positionCoach;T.moveCoach=moveCoach;
})(typeof window!=='undefined'?window:globalThis);

if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 const boardPanel=document.querySelector('.review-board-panel');if(!boardPanel||typeof renderGameReview!=='function')return;
 const card=document.createElement('section');card.id='reviewCoach';card.className='review-coach';card.setAttribute('aria-label','Treinador de revisão');boardPanel.prepend(card);
 const make=(tag,str,cls)=>{const n=document.createElement(tag);n.textContent=str;if(cls)n.className=cls;return n};
 let detailOpen=false,signature='';
 function explore(start,line){
  if(reviewBusy||!line?.pv?.length)return;
  let p=start,positions=[p],moves=[];
  for(const u of line.pv.slice(0,12)){const m=C.legal(p).find(x=>C.key(x)===u);if(!m)break;moves.push(C.san(p,m));p=C.apply(p,m);positions.push(p)}
  if(!moves.length)return;
  reviewVariation={positions,moves,index:1};reviewArrowOverride=null;renderGameReview();
 }
 function renderCoach(){
  const v=reviewVariation,p=v?v.positions[v.index]:reviewGame.positions[reviewIndex];if(!p)return;
  const i=v?v.index:reviewIndex,positions=v?v.positions:reviewGame.positions,prev=positions[i-1],r=v?reviewLiveRow(v):reviewRows[i-1],meta=v?reviewLiveMeta(v):null;
  const prior=prev?(v?meta.scores.get(C.fen(prev))?.lines?.[0]:reviewScores[i-1]?.lines?.[0]):null;
  const next=v?meta.scores.get(C.fen(p))?.lines?.[0]:reviewScores[i]?.lines?.[0];
  const move=prev?C.legal(prev).find(m=>C.fen(C.apply(prev,m))===C.fen(p)):null;
  const d=move?reviewModel.moveCoach(C,prev,C.key(move),prior,next,r):reviewModel.positionCoach(C,p,next);
  if(!d)return;
  const key=C.fen(p)+'|'+(prev?C.fen(prev):'')+'|'+(v?'variation':'game');
  if(key!==signature){detailOpen=false;signature=key}
  card.replaceChildren();card.dataset.kind=d.kind||'position';
  const header=make('div','','review-coach-head'),avatar=make('span','♞','review-coach-avatar');
  avatar.setAttribute('aria-hidden','true');
  const title=make('div','','review-coach-title');title.append(make('small',v?'TREINADOR · VARIANTE':'TREINADOR CAISSA'),make('strong',d.headline));
  header.append(avatar,title);const evaluation=make('span',$('reviewEval').textContent,'review-coach-eval');header.append(evaluation);
  card.append(header,make('p',d.message,'review-coach-message'));
  const actions=make('div','','review-coach-actions');
  function action(label,fn){const b=make('button',label);b.type='button';b.disabled=reviewBusy;b.onclick=fn;actions.append(b)}
  if(prev&&d.bestUci&&d.bestUci!==C.key(move))action('Ver melhor lance',()=>explore(prev,prior));
  if(next&&d.replyUci)action('Ver resposta',()=>explore(p,next));
  if(!prev&&next&&d.best)action('Ver ideia do motor',()=>explore(p,next));
  if(v)action('Voltar à partida',()=>{reviewVariation=null;reviewArrowOverride=null;renderGameReview()});
  if(actions.children.length)card.append(actions);
  if(d.facts?.length||d.best||d.reply){const details=make('details','','review-coach-details');details.open=detailOpen;details.ontoggle=()=>{if(details.isConnected)detailOpen=details.open};
   details.append(make('summary','Entender a posição'));
   for(const fact of (d.facts||[]).slice(0,6))details.append(make('p',fact));
   if(d.best)details.append(make('p','Melhor linha: '+d.best));
   if(d.reply)details.append(make('p','Continuação após o lance: '+d.reply));
   details.append(make('small','Explicações baseadas nas regras e nas variantes do Stockfish; não são uma prova completa de estratégia.'));
   card.append(details);
  }
 }
 const previous=renderGameReview;renderGameReview=function(...args){const result=previous.apply(this,args);renderCoach();return result};
 renderCoach();
});


// Tactical post-game review: reuse the same verified engine review and keep scored attempts isolated.
(function(root){
 const T=root.Training;
 T.tacticalReviewPGN=function(C,fen,ucis){
  let p=C.parse(fen);const start=C.fen(p),san=[];
  for(const u of ucis){const m=C.legal(p).find(x=>C.key(x)===u);if(!m)throw Error('Lance ilegal na revisão tática: '+u);san.push((p.t===1?p.full+'. ':p.full+'... ')+C.san(p,m));p=C.apply(p,m)}
  return '[FEN "'+start+'"]\n\n'+san.join(' ')+' *';
 };
})(typeof window!=='undefined'?window:globalThis);
if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 if(typeof renderReview!=='function'||!$('reviewPosition')||!$('liveReviewEnabled'))return;
 let origin=null,labels=new Map(),labelToken=-1,freePrefs=null;
 const key=(fen,uci)=>fen+' '+uci;
 const button=(id,label,fn)=>{const b=el('button',label);b.type='button';if(id)b.id=id;b.onclick=fn;return b};
 const ready=()=>!!puzzle&&done&&!busy&&sessionMode!=='rush';
 const initial=()=>C.move(C.parse(puzzle.fen),line[0]);
 const analyze=button('tacticalAnalyze','Analisar posição',()=>{if(ready())launch(initial(),[],'Posição inicial do exercício')});
 $('reviewPosition').after(analyze);
 const back=button('tacticalReviewReturn','← Voltar ao treino tático',()=>{
  if(!origin)return;
  if(reviewBusy){$('reviewStatus').textContent='Cancele ou conclua a classificação antes de voltar ao treino.';return}
  if(origin.token===sessionToken&&reviewGame.positions.length&&C.fen(reviewGame.positions[0])===origin.fen&&reviewGame.moves.map(m=>m.uci).join(' ')===origin.moves.join(' ')){
   for(let i=0;i<reviewRows.length;i++){const r=reviewRows[i];if(r&&reviewKinds[r.kind])labels.set(key(C.fen(reviewGame.positions[i]),r.uci),r.kind)}
  }
  $('liveReviewEnabled').checked=origin.live;origin=null;back.hidden=true;context.hidden=true;showPage('train');renderReview();
 });
 back.hidden=true;const context=el('p','','muted');context.id='tacticalReviewContext';context.hidden=true;$('reviewStatus').before(back,context);
 function launch(pos,moves,title){
  if(!ready()||reviewBusy||reviewLiveActive||analysisRunning||practiceEvaluating||enginePracticeSide){feedback('Encerre a análise atual antes de abrir a revisão.');return}
  try{
   const fen=C.fen(pos),pgn=Training.tacticalReviewPGN(C,fen,moves);
   if(analysisMode)$('analysisExit').click();
   origin={token:sessionToken,fen,moves:moves.slice(),live:$('liveReviewEnabled').checked};back.hidden=false;context.hidden=false;context.textContent=title+' · avaliação do motor, sem alterar o rating tático.';
   reviewModeSet(moves.length?'game':'position');$('reviewPGN').value=pgn;$('reviewFEN').value=fen;
   $('liveReviewEnabled').checked=true;showPage('review');$('reviewRun').click();
  }catch(e){feedback(e.message,'bad')}
 }
 function errorsForPuzzle(){
  const previous=stats.history.slice().reverse().find(h=>h.puzzle.id===puzzle.id&&Array.isArray(h.mistakes)&&h.mistakes.length)?.mistakes||[];
  return [...new Map([...mistakes,...previous].filter(x=>x&&typeof x.fen==='string'&&typeof x.uci==='string').map(x=>[key(x.fen,x.uci),x])).values()].slice(0,20);
 }
 function addBadge(b,k){const kind=labels.get(k);if(!kind||!reviewKinds[kind])return;const badge=reviewMark(kind);b.prepend(badge);b.title=reviewKinds[kind][1];}
 const oldRender=renderReview;renderReview=function(){
  oldRender();if(!ready())return;
  if(labelToken!==sessionToken){labels=new Map();labelToken=sessionToken}
  const panel=$('reviewLine'),errors=errorsForPuzzle(),wrong=[...panel.querySelectorAll('.review-step.wrong')];
  errors.forEach((x,i)=>{if(wrong[i])addBadge(wrong[i],key(x.fen,x.uci))});
  let p=initial();const solution=[...panel.querySelectorAll('.review-step:not(.wrong)')].slice(1);
  for(const [i,u] of line.slice(1).entries()){const m=C.legal(p).find(x=>C.key(x)===u);if(!m)break;if(solution[i])addBadge(solution[i],key(C.fen(p),u));p=C.apply(p,m)}
  const actions=el('div','','tools');actions.id='tacticalReviewActions';
  actions.append(button('tacticalClassify','Classificar solução com Stockfish',()=>launch(initial(),line.slice(1),'Solução de referência (não necessariamente todos os lances que você jogou)')));
  errors.forEach(x=>{const b=button(null,'Classificar '+x.san,()=>{try{launch(C.parse(x.fen),[x.uci],'Seu lance fora da solução: '+x.san)}catch(e){feedback(e.message,'bad')}});addBadge(b,key(x.fen,x.uci));actions.append(b)});
  panel.append(el('small','★ / ✓ indicam a solução cadastrada; ? indica lance fora dela. As classificações coloridas abaixo são calculadas pelo Stockfish após o treino.'),actions);
 };
 const oldControls=controls;controls=function(){oldControls();analyze.disabled=!ready()||analysisMode;if(origin&&origin.token!==sessionToken){origin=null;back.hidden=true;context.hidden=true}};
 // Existing "Rever solução/erro" also starts finite automatic evaluation without changing saved preferences.
 const oldOpen=openReview;openReview=function(pos,wrong=null){
  if(ready()&&!analysisMode){freePrefs={auto:$('autoAnalyze').checked,infinite:$('liveInfinite').checked};$('autoAnalyze').checked=true;$('liveInfinite').checked=false}
  oldOpen(pos,wrong);
 };
 function restore(){if(freePrefs){$('autoAnalyze').checked=freePrefs.auto;$('liveInfinite').checked=freePrefs.infinite;freePrefs=null}}
 const oldExit=$('analysisExit').onclick;$('analysisExit').onclick=()=>{oldExit();restore()};
 const oldLoad=load;load=function(i){restore();oldLoad(i)};
 controls();
});
