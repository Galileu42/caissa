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
root.Training={setup,update,due,range,elo,ratedAttempt,summary};if(typeof module!=='undefined')module.exports=root.Training;
})(typeof window!=='undefined'?window:globalThis);
