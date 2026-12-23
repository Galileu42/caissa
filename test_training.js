const assert=require('assert'),T=require('./training.js'),C=require('./chess.js');
const p={id:'a',rating:1200,themes:'fork knightMove'};const s=T.setup({rating:1200,history:[]});let now=Date.now();
T.update(s,p,false,now);assert(s.rating<1200);assert(s.skills.fork.rating<1200);assert.equal(T.due(s,now).length,0);assert.equal(T.due(s,now+600000).length,1);
T.update(s,p,true,now+600000);assert.equal(s.cards.a.interval,1);T.update(s,p,true,now+86400000);assert.equal(s.cards.a.interval,3);T.update(s,p,true,now+4*86400000);assert(s.cards.a.interval>=6);assert.equal(s.skills.fork.n,4);assert.equal(s.skills.knightMove.wins,3);assert.equal(T.range(s,['fork']).length,2);
let f='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';assert.equal(C.fen(C.parse(f)),f);assert.equal(C.fen(C.move(C.parse(f),'e2e4')),'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1');
const old=T.setup({history:[{puzzle:p,ok:false,time:new Date(now).toISOString()}],rating:1188});assert.equal(old.rating,1188);assert.equal(old.skills.fork.n,1);console.log('Rating independente, migração, revisão espaçada, faixa adaptativa e FEN OK');

const n=T.setup({history:[],rating:1200});const a=T.ratedAttempt(n,p,true,{seconds:10,correctMoves:2});assert(a.rated);assert(n.rating>1200);const r=n.rating;const b=T.ratedAttempt(n,p,false,{seconds:20,wrongMoves:1});assert(!b.rated);assert.equal(n.rating,r);assert.equal(n.skills.fork.n,1);const c=T.ratedAttempt(n,{...p,id:'b'},true,{rated:false,seconds:30});assert(!c.rated);assert.equal(n.rating,r);const summary=T.summary(n);assert.equal(summary.ratedN,1);assert.equal(summary.meanSeconds,20);assert.equal(summary.wins,2);assert.equal(summary.wrongMoves,1);assert.equal(summary.correctMoves,2);assert(summary.provisional);assert.equal(summary.points.length,1);console.log('Rating sem inflação por repetição, métricas e revisão OK');

const sample=Array.from({length:80},(_,i)=>({puzzle:{id:'e'+i,rating:1400,themes:'mateIn1'},ok:i<40,rated:true}));const est=T.estimate(sample,'mateIn1');assert(est.rating>1350&&est.rating<1450);assert.equal(est.n,80);assert.equal(est.accuracy,50);assert(est.lower<est.rating&&est.upper>est.rating);assert.equal(T.estimate([...sample,sample[0],{...sample[0],puzzle:{...sample[0].puzzle,id:'new'},rated:false}]).n,80);assert(T.estimate([]).provisional);assert.equal(T.estimate(sample,'fork').n,0);console.log('Estimativa por dificuldade, faixa de incerteza e exclusão de repetições OK');

{
 const R=require('./training.js'),C=require('./chess.js'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 const game=R.parseReviewPGN('[White "A"]\n[Black "B"]\n1.e4 e5 (1...c5) 2.Nf3 {comment} Nc6 $1 *',C,start);
 require('node:assert/strict').equal(game.moves.length,4);
 require('node:assert/strict').equal(game.tags.White,'A');
 require('node:assert/strict').equal(game.moves[2].uci,'g1f3');
 require('node:assert/strict').throws(()=>R.parseReviewPGN('1.e5',C,start));
 const a={type:'cp',score:100,pv:['e2e4']},b={type:'cp',score:500,pv:[]};
 require('node:assert/strict').equal(R.reviewClassification(a,b,'d2d4').kind,'blunder');
 require('node:assert/strict').equal(R.reviewClassification(a,b,'e2e4').kind,'best');
 require('node:assert/strict').equal(R.reviewClassification(a,{type:'cp',score:-100,pv:[]},'d2d4').kind,'excellent');
}

{const R=require('./training.js'),assert=require('node:assert/strict');const h=[{rated:true,ratingAfter:1210,ratingBefore:1200,time:'2026-12-01T10:00:00Z',ok:true},{rated:false,ratingAfter:1210},{rated:true,ratingAfter:1190,ratingBefore:1210,time:'2026-12-08T10:00:00Z',ok:false},{rated:true}];assert.deepEqual(R.ratingHistory(h).map(x=>x.rating),[1210,1190]);assert.equal(R.ratingHistory(h,1)[0].index,2);assert.equal(R.ratingHistory(h,'7d',Date.parse('2026-12-08T12:00:00Z')).length,1);}

{const R=require('./training.js'),C=require('./chess.js'),assert=require('node:assert/strict');assert.equal(R.expectedScore({type:'cp',score:0,wdl:[100,800,100]}),.5);assert.equal(R.gameAccuracy([{accuracy:100,weight:1},{accuracy:10,weight:0}]),100);assert.equal(R.gameAccuracy([{accuracy:100,weight:0}]),null);assert.ok(R.gameAccuracy([{accuracy:100,weight:1},{accuracy:25,weight:2}])<50);const p=C.parse('4k3/8/8/3q4/8/5N2/8/4K3 w - - 0 1');const m=C.legal(p).find(x=>C.key(x)==='f3e5');assert.ok(m);assert.ok(Array.isArray(R.reviewMotifs(C,p,m)));}

{const T=require('./training.js'),C=require('./chess.js'),assert=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const tree=T.parseStudyTree('[White "A"]\n1.e4 e5 (1...c5 $1 {Siciliana} 2.Nf3 (2.d4) d6) 2.Nf3 Nc6 *',C,start);
const e4=tree.root.children[0];assert.deepEqual(e4.children.map(x=>x.uci),['e7e5','c7c5']);assert.equal(e4.children[1].comment,'Siciliana');assert.deepEqual(e4.children[1].children.map(x=>x.uci),['g1f3','d2d4']);const re=T.parseStudyTree(T.exportStudyTree(tree,C,start),C,start);assert.deepEqual(re.root,tree.root);assert.throws(()=>T.parseStudyTree('1.e4 (1.e5)',C,start));const p=C.parse('8/4k3/8/8/3P4/8/4K3/8 w - - 0 1');assert.equal(T.strategicFeatures(C,p,1).passed,1);assert.equal(T.strategicFeatures(C,p,1).isolated,1);
console.log('Nested PGN import/export and strategic features OK');}


{const T=require('./training.js'),C=require('./chess.js'),assert=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 const raw='[White "A"]\n[Result "1-0"]\n\n1.e4 {ignore 0-1 here} e5 (1...c5 0-1) 1-0\n\n[White "B"]\n[Result "*"]\n\n1.d4 d5 *';
 const games=T.splitPGNGames(raw);assert.equal(games.length,2);assert.equal(T.parseReviewPGN(games[0],C,start).moves.length,2);assert.equal(T.parseReviewPGN(games[1],C,start).tags.White,'B');
 const opera='1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0';
 assert(C.mate(T.parseReviewPGN(opera,C,start).positions.at(-1)));
 const now=new Date('2026-12-08T12:00:00'),h=[{time:now.toISOString(),rated:true,ok:true,puzzle:{id:'1',themes:'fork'},seconds:60},{time:now.toISOString(),rated:true,ok:false,puzzle:{id:'2',themes:'fork'},seconds:20}];
 const x=T.recentThemeStats(h,+now)[0];assert.equal(x.n,2);assert.equal(x.accuracy,50);assert(x.lower<50&&x.upper>50);assert.equal(T.studyCalendar(h,[],35,now).at(-1).seconds,80);
 assert(T.candidateFeedback({type:'cp',score:0,wdl:[100,800,100]},{type:'cp',score:0,wdl:[100,800,100]}).acceptable);
 assert(!T.candidateFeedback({type:'cp',score:400},{type:'cp',score:400}).acceptable);
 console.log('PGN collection, historical game, calendar, confidence interval and candidate evaluation OK');
}


{const T=require('./training.js'),C=require('./chess.js'),assert=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 assert(T.extraLessons.length>=24);
 for(const l of T.extraLessons){const p=C.parse(l[2]);assert(!C.checked(p,-p.t),l[1]+': illegal initial position');assert(l[5]>=0&&l[5]<l[4].length,l[1]);}
 for(const g of T.classicGames){const p=T.parseReviewPGN(T.classicPGN(g),C,start);assert(C.mate(p.positions.at(-1)),g.title);assert(p.tags.Result==='1-0');}
 const rows=T.unifiedStudySearch({repertoire:[{name:'Siciliana',moves:['e2e4','c7c5']}],errors:[],games:[]},'siciliana',T.extraLessons,T.classicGames);assert.equal(rows[0].type,'repertoire');
 assert(T.unifiedStudySearch({},'reti',T.extraLessons,T.classicGames).some(x=>x.type==='classic'));
 console.log('Expanded curriculum, historical game legality and normalized unified search OK');
}

{
 const T=require('./training.js'),C=require('./chess.js'),assert=require('node:assert/strict');
 const p=C.parse('1r4k1/8/1p1R4/8/8/8/8/6K1 w - - 0 1');
 const before={type:'cp',score:0,pv:['d6d8','b8d8'],depth:14},after={type:'cp',score:500,pv:['b8b6','g1f2'],depth:14};
 const r=T.reviewClassification(before,after,'d6b6');
 const d=T.moveCoach(C,p,'d6b6',before,after,r);
 assert.equal(d.kind,'blunder');assert.match(d.message,/torre em b6/);assert.match(d.message,/sem recaptura imediata legal/);assert.equal(d.replyUci,'b8b6');assert.equal(d.bestUci,'d6d8');
 assert.equal(T.moveCoach(C,p,'d6b6',null,null,null).kind,'pending');
 assert(!T.moveCoach(C,p,'d6b6',before,{...after,pv:['a1a8']},r).message.includes('capturar a torre'));
 const pos=T.positionCoach(C,C.apply(p,C.legal(p).find(x=>C.key(x)==='d6b6')),after);assert.match(pos.message,/capturar a torre em b6/);
 const mate=C.parse('7k/8/5KQ1/8/8/8/8/8 w - - 0 1');
 assert.match(T.moveCoach(C,mate,'g6g7',null,null,null).message,/Xeque-mate/);
 const stall=C.parse('7k/8/5KQ1/8/8/8/8/8 w - - 0 1');
 assert.match(T.moveCoach(C,stall,'g6f7',null,null,null).message,/afogamento/);
 assert.match(d.message,/As brancas jogaram Rxb6/);
 assert.match(d.message,/Uma escolha mais forte seria Rd8\+/);
 assert.match(d.message,/0,00 para -5,00/);
 assert(!/\bmotor\b/i.test([d.message,...d.facts,pos.message].join(' ')));
 const opening=C.parse('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
 const openingIdea=T.positionCoach(C,opening,{type:'cp',score:28,pv:['g1f3','d7d5','d2d4'],depth:18});
 assert.match(openingIdea.message,/desenvolve o cavalo para f3/);
 assert.match(openingIdea.message,/d4 e e5 no centro/);
 const black=C.parse('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1');
 const blackBefore={type:'cp',score:70,pv:['g8f6','d2d4'],depth:18},blackAfter={type:'cp',score:80,pv:['e2e4','h7h5'],depth:18};
 const blackCoach=T.moveCoach(C,black,'a7a6',blackBefore,blackAfter,T.reviewClassification(blackBefore,blackAfter,'a7a6'));
 assert.match(blackCoach.message,/As pretas jogaram a6/);assert.match(blackCoach.message,/Nf6/);assert.match(blackCoach.message,/\+0,70 para -0,80/);
 assert(!/\bmotor\b/i.test([blackCoach.message,...blackCoach.facts,openingIdea.message].join(' ')));
 console.log('Coach: legal PV, unrecapturable rook, illegal PV rejection, pending analysis, mate and stalemate OK');
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict');
 const fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 12';
 const pgn=T.tacticalReviewPGN(C,fen,['e7e5','e2e4']);const g=T.parseReviewPGN(pgn,C,fen);
 a.deepEqual(g.moves.map(m=>m.uci),['e7e5','e2e4']);a.equal(g.moves[0].number,12);a.equal(g.moves[0].side,-1);
 a.throws(()=>T.tacticalReviewPGN(C,fen,['e2e4']),/ilegal/);a.equal(T.parseReviewPGN(T.tacticalReviewPGN(C,fen,[]),C,fen).moves.length,0);
 console.log('Tactical review PGN: black-to-move, legal moves and empty analysis OK');
}

{const T=require('./training.js'),a=require('node:assert/strict');
 a.deepEqual(T.goalSummary([{seconds:1800},{seconds:1900},{seconds:1799}],30),{completed:2,streak:2,remaining:1});
 a.deepEqual(T.goalSummary([{seconds:0},{seconds:1800},{seconds:1800}],30),{completed:2,streak:2,remaining:0});
 a.deepEqual(T.goalSummary([{seconds:1800},{seconds:0},{seconds:1}],30),{completed:1,streak:0,remaining:1799});
 a.deepEqual(T.goalSummary([],30),{completed:0,streak:0,remaining:1800});
 console.log('Dashboard goal streak, completed days, remaining seconds and empty history OK');
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 a.equal(T.openingCatalog.length,3865);a.equal(new Set(T.openingCatalog.map(x=>x[0])).size,500);
 a.ok(T.openingSearch('siciliana najdorf','B').length>0);a.ok(T.openingSearch('B90').length>0);
 // Validate every line with a shared prefix cache, avoiding repeated SAN conversion.
 const cache=new Map([['',C.parse(start)]]);
 for(const [eco,name,pgn] of T.openingCatalog){let prefix='',p=cache.get('');for(const token of pgn.replace(/\d+\.(?:\.\.)?/g,' ').trim().split(/\s+/)){const next=prefix+' '+token;if(!cache.has(next)){const m=C.legal(p).find(m=>C.san(p,m).replace(/[+#?!]+$/g,'')===token.replace(/[+#?!]+$/g,''));a.ok(m,eco+' '+name+': '+token);cache.set(next,C.apply(p,m))}p=cache.get(next);prefix=next}}
 const p=C.parse(start),m=C.legal(p).find(m=>C.key(m)==='e2e4');a.match(T.openingComment(C,p,m),/centro|centrais/);
 console.log('All 3865 opening reference lines legal; all 500 ECO codes; search and commentary OK');
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 const rows=[{name:'Italian',side:1,moves:['e2e4','e7e5','g1f3']},{name:'Sicilian',side:-1,moves:['e2e4','c7c5']}];
 const back=T.repertoireImport(C,T.repertoirePGN(C,rows,start),start,1);
 a.deepEqual(back.map(({name,side,moves})=>({name,side,moves})),rows);
 const h=Array.from({length:6},(_,i)=>({ok:i<2,puzzle:{themes:'fork fork pin'}}));a.equal(T.skillReport(h)[0].n,6);a.equal(T.skillReport(h)[0].accuracy,33);
 console.log('Repertoire PGN roundtrip and skill diagnostics OK');
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict');
 a.equal(T.positionPhase(C,C.parse('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1')),'Abertura');
 a.equal(T.positionPhase(C,C.parse('7k/8/5K2/8/8/8/8/3Q4 w - - 0 1')),'Final');
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 const f=T.positionFeatures(C,C.parse(start));a.equal(f[1].material,39);a.equal(f[-1].isolated,0);
 const lines=[{side:1,name:'A',moves:['e2e4','e7e5']},{side:1,name:'B',moves:['e2e4','c7c5']}];
 a.deepEqual(T.repertoireContinuations(C,start,lines,1,start)[0].names,['A','B']);
 a.equal(T.openingSchedule({},false,0).due,600000);a.equal(T.openingSchedule({},true,0).due,2*86400000);
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict');
 for(const lesson of T.endingLessons){const p=C.parse(lesson.fen);a.equal(C.checked(p,-p.t),false,lesson.name);a.ok(C.legal(p).length>0,lesson.name)}
}


{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict');
 const now=Date.parse('2026-12-09T12:00:00Z'),day=86400000;
 const h=(days,ok,rated=true)=>({time:new Date(now-days*day).toISOString(),ok,rated,puzzle:{themes:'fork'}});
 const r=T.coachingReport([h(1,true),h(2,false),h(8,true),h(1,true,false),h(20,false),h(-1,true)],now);
 a.deepEqual(r.recent,{n:2,ok:1,accuracy:50});a.deepEqual(r.previous,{n:1,ok:1,accuracy:100});
 a.equal(T.coachingReport([],now).recent.accuracy,null);
 a.deepEqual(T.repertoireHealth([{side:1,due:now-1,streak:0},{side:-1,due:now+1,streak:2}],now),[{side:1,total:1,due:1,newLines:1},{side:-1,total:1,due:0,newLines:0}]);
 const facts=T.structureFacts(C,C.parse('7k/8/3p4/4P3/8/8/P7/7K w - - 0 1'));
 a.deepEqual(facts.passed[1],['a2']);a.deepEqual(facts.passed[-1],[]);a.deepEqual(facts.openFiles,['b','c','f','g','h']);
 a.deepEqual(T.enginePreset(16,'performance'),{threads:8,hash:1024});
 a.deepEqual(T.enginePreset(1,'quiet'),{threads:1,hash:128});
}

{const T=require('./training.js'),a=require('node:assert/strict'),day=86400000;
 const good=T.fsrsReview({},3,0);a.equal(good.fsrs.stability,2.4);a.equal(good.due,2*day);
 const later=T.fsrsReview(good,3,good.due);a.ok(later.fsrs.stability>good.fsrs.stability);
 const lapse=T.fsrsReview(later,1,later.due);a.ok(lapse.fsrs.stability<=later.fsrs.stability);a.equal(lapse.due-later.due,600000);
 a.equal(T.fsrsReview({},4,0).due,6*day);a.throws(()=>T.fsrsReview({},5,0));
 a.deepEqual(T.dailyProgress([{minutes:10},{minutes:20}],[1,1]),{total:30,completed:20,percent:67});
}

{const T=require('./training.js'),C=require('./chess.js'),a=require('node:assert/strict'),start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
 const gaps=T.repertoireGaps(C,start,[{side:1,name:'A',moves:['e2e4']}],1,start,[{uci:'e2e4',n:100},{uci:'d2d4',n:80},{uci:'a1a8',n:999}]);a.deepEqual(gaps,[{uci:'d2d4',n:80,san:'d4'}]);
 a.deepEqual(T.tablebaseMoveResult({category:'win',moves:[{uci:'a2a3',category:'loss'}]},'a2a3'),{before:2,after:2,preserved:true});
 a.equal(T.tablebaseMoveResult({category:'win',moves:[{uci:'a2a3',category:'draw'}]},'a2a3').preserved,false);
 a.equal(T.tablebaseMoveResult({category:'unknown',moves:[]},'a2a3'),null);
 a.equal(T.clockCredit(1000,2000),1000);a.equal(T.clockCredit(0,20000),0);
}

// Positional ideas report observable features, not engine evaluations.
{
 const T=TrainingForPositionTest(), C=require('./chess.js');
 const p=C.parse('4k3/8/4P3/8/8/8/8/4K3 w - - 0 1');
 assert(T.positionalIdeas(C,p).some(x=>x.includes('passado')));
 assert(!T.positionalIdeas(C,p).some(x=>x.includes('Na abertura')));
 const q=C.parse('4k3/8/8/8/8/8/4r3/4K3 w - - 0 1');
 assert.equal(T.positionalIdeas(C,q).length,1);
 assert.match(T.positionalIdeas(C,q)[0],/xeque/);
}
function TrainingForPositionTest(){return require('./training.js')}

{
 const p=C.parse('4k3/8/8/3N4/2P5/8/8/4K3 w - - 0 20');
 const z=T.positionalProfile(C,p);assert(z.outposts.includes('d5'));assert(!z.exposed.length);
 const q=C.parse('4k3/2p5/8/3N4/2P5/8/8/4K3 w - - 0 20');assert(!T.positionalProfile(C,q).outposts.includes('d5'));
 const r=C.parse('4k3/8/4r3/8/4Q3/8/8/4K3 w - - 0 20');assert(T.positionalProfile(C,r).exposed.some(x=>x.square==='e4'));
 const now=Date.parse('2026-12-10T00:00:00Z'),history=Array.from({length:6},(_,i)=>({time:new Date(now-i*1000).toISOString(),ok:i===0,puzzle:{id:String(i),themes:'defensiveMove'}}));
 const plan=T.adaptiveCoachPlan([...history,history[0]],60,now);assert.equal(plan.distinct,6);assert.equal(plan.skills.find(x=>x.name==='Defesa').accuracy,17);assert.equal(plan.plan[0].name,'Defesa');assert.equal(plan.plan.reduce((n,x)=>n+x.minutes,0),60);assert.equal(T.adaptiveCoachPlan([],15,now).plan.reduce((n,x)=>n+x.minutes,0),15);
 console.log('Positional profile: pawn-supported outposts, challenges, exposed pieces; adaptive plan distinct samples and budget OK');
}

{
 const p=C.parse('4k3/8/8/3N4/2P5/8/8/4K3 w - - 0 20');
 const x=T.tacticalPressure(C,p,1);assert(Number.isInteger(x.kingPressure));assert(Array.isArray(x.exposed));
 assert.deepEqual(T.strategicContrast(C,p,{steps:[]},{steps:[]}),[]);
}

{
 const start=C.parse(f);
 const before={type:'cp',score:15,pv:['d2d4','d7d5','g1f3','b8c6']};
 const after={type:'cp',score:70,pv:['d7d5','e4d5','d8d5']};
 const review=T.moveCoach(C,start,'e2e4',before,after,{kind:'inaccuracy'});
 assert(review.facts.some(x=>x.includes('pressão geométrica')&&x.includes('1 → 0')));
 const short=T.moveCoach(C,start,'e2e4',{...before,pv:['d2d4']},after,{kind:'inaccuracy'});
 assert(!short.facts.some(x=>x.includes('pressão geométrica')));
 assert.equal(T.detailedCoach('auto',1599),false);
 assert.equal(T.detailedCoach('auto',1600),true);
 assert.equal(T.detailedCoach('simple',2000),false);
 assert.equal(T.detailedCoach('deep',1100),true);
 console.log('Contraste entre linhas legais e detalhamento por rating tático OK');
}

{
 // Legal final combination of the Opera Game. Scores are controlled fixtures.
 const pos=C.parse('4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16');
 const move='b3b8',best={depth:18,type:'mate',score:2,pv:[move,'d7b8','d1d8']};
 const other={depth:18,type:'cp',score:0,pv:['b3b7']};
 const reply={depth:18,type:'mate',score:-1,pv:['d7b8','d1d8']};
 const classify=(a,b,c)=>T.reviewClassification(a,c,move,T.reviewEvidence(C,pos,move,[a,b],c));
 assert.equal(classify(best,other,reply).kind,'brilliant');
 assert.equal(classify(best,{...other,score:1000},reply).kind,'best');
 assert.equal(classify(best,other,{...reply,pv:['d7b8','d1d7']}).kind,'great');
 assert.equal(classify(best,other,{...reply,pv:['d7b8']}).kind,'great');
 assert.equal(classify(best,other,{...reply,score:1}).kind,'best');
 assert.equal(classify(best,{...other,depth:12},reply).kind,'best');
 assert.equal(classify(best,other,{...reply,depth:10}).kind,'best');
 assert.equal(classify(best,other,{...reply,depth:10}).provisional,true);
 assert.equal(T.reviewClassification(best,reply,move,{brilliant:true,great:true,forced:true}).kind,'best');
 // The reply takes a different piece. A rook loss alone cannot justify a sacrifice.
 const different=C.parse('4k3/8/8/8/8/8/r7/R3K2R w K - 0 1');
 const a={type:'cp',score:240,depth:18,pv:['h1h2','a2a1']};
 const b={type:'cp',score:-240,depth:18,pv:['a2a1','e1d2','a1a2']};
 assert.equal(C.move(C.move(different,'h1h2'),'a2a1').b[C.idx('a1')],'r');
 const evidence=T.reviewEvidence(C,different,'h1h2',[a,{...other,pv:['e1d1']}],b);
 assert.equal(evidence.great,true);assert.equal(evidence.brilliant,false);
 assert.equal(T.reviewEvaluation({t:-1},{type:'mate',score:0}),'1–0 · mate');
 assert.equal(T.reviewEvaluation({t:1},{type:'mate',score:0}),'0–1 · mate');
 assert.equal(T.reviewEvaluation({t:-1},{type:'mate',score:3}),'−M3');
 assert.equal(T.reviewEvaluation({t:-1},{type:'cp',score:-80}),'+0.80');
 const history=[{puzzle:{id:'old',themes:'fork'},time:new Date(now).toISOString(),ok:false}];
 assert.deepEqual(T.adaptiveCoachPlan([],60,now).plan.map(x=>x.action),['mixed','endgame','review']);
 assert.equal(T.adaptiveCoachPlan(history,60,now).plan[1].action,'errors');
 history.push({...history[0],ok:true,rated:false});
 assert.equal(T.adaptiveCoachPlan(history,60,now).plan[1].action,'endgame');
 console.log('Sacrifices, forced lines, mate perspective and plan actions OK');
}

{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const p=C.parse('4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1');
 const overview=T.positionOverview(C,p);
 a.match(overview.summary,/brancas têm a vez/);
 a.match(overview.facts.find(x=>x.label==='Tensões e ameaças').text,/e4 × d5/);
 a.match(overview.facts.find(x=>x.label==='Tensões e ameaças').text,/exd5/);
 a.match(overview.facts.find(x=>x.label==='Centro').text,/d5.*e4/);
 const black=C.parse('4k3/8/8/3p4/4P3/8/8/4K3 b - - 0 1');
 const b=T.positionOverview(C,black);a.match(b.summary,/pretas têm a vez/);a.match(b.facts[0].text,/d5 × e4/);a.match(b.facts[0].text,/dxe4/);
 const end=C.parse('4k3/8/4P3/8/8/8/8/R3K3 w - - 0 1');
 const e=T.positionOverview(C,end);a.match(e.facts.find(x=>x.label==='Estrutura de peões').text,/passados em e6/);a.match(e.facts.find(x=>x.label==='Posicionamento e atividade').text,/a1 \(aberta\)/);
 const mate=C.parse('7k/6Q1/5K2/8/8/8/8/8 b - - 0 1');a.match(T.positionOverview(C,mate).summary,/Xeque-mate/);
 const best=T.positionCoach(C,p,{type:'cp',score:80,depth:18,pv:['e4d5','e8d7']});a.match(best.message,/exd5/);a.match(best.message,/capturar o peão em d5/);
 const invalid=T.positionCoach(C,p,{type:'cp',score:100,pv:['a1a8']});a(!invalid.best);
 console.log('Position overview: both sides, pawn tension, legal captures, central control, passed pawn, open rook file, mate; current recommendation verified');
}

{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const p=C.parse('4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1');
 const report=T.candidateReport(C,p,[{type:'cp',score:100,depth:18,pv:['e4d5','e8d7']},{type:'cp',score:30,depth:18,pv:['e4e5']},{type:'cp',score:90,depth:19,pv:['e4d5']},{type:'cp',score:200,depth:18,pv:['a1a8']},{type:'cp',score:10,depth:16,pv:['e1d1']}]);
 a.equal(report.length,3);a.equal(report[0].san,'exd5');a.equal(report[1].gap,70);a.equal(report[2].gap,null);
 a(report[0].ideas.some(x=>x.includes('captura')));
 const facts=T.positionOverview(C,p).facts;a(facts[0].squares.includes('e4')&&facts[0].squares.includes('d5'));
 const rows=[{side:1,weight:1,accuracy:65,loss:.12,provisional:false},{side:-1,weight:1,accuracy:99,loss:.01,provisional:true},{side:1,weight:0,accuracy:100,loss:0}];
 const phase=T.phaseReport(C,[p,p,p],rows);a.equal(phase.find(x=>x.side===1&&x.phase==='Final').worstPly,1);a.equal(phase.find(x=>x.side===-1&&x.phase==='Final').n,0);
 const now=Date.now(),old={puzzle:{id:'same',themes:'fork'},time:new Date(now-1000).toISOString(),ok:false},recent={...old,time:new Date(now).toISOString(),ok:true};
 a.equal(T.adaptiveCoachPlan([recent,old],60,now).plan[1].action,'endgame');
 console.log('Candidate evidence, exact highlighted squares, phase diagnostics and chronological training plan OK');
}

{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const checks=[
 ['4k3/8/8/8/3p1N2/8/8/4K3 w - - 0 1','f4d3',['f4h5','d4d3'],['denial','blockade']],
 ['4k3/8/8/3P1n2/8/8/8/4K3 b - - 0 1','f5d6',['f5h4','d5d6'],['denial','blockade']],
 ['4k3/8/8/8/3p4/8/8/R5K1 w - - 0 1','a1d1',['a1a2','d4d3'],['contested','file']],
 ['4k3/4b3/8/8/8/8/8/R5K1 w - - 0 1','a1e1',['a1d1','e7d6'],['restriction']],
 ['4k3/8/8/8/2P5/2N5/8/4K3 w - - 0 1','c3d5',[],['outpost']],
 ['4k3/8/4p3/8/2P5/2N5/8/4K3 w - - 0 1','c3d5',[],[]],
 ];
 for(const [fen,best,alt,kinds] of checks){
  const p=C.parse(fen),line={pv:[best]},other={pv:alt};
  const facts=T.strategyReport(C,p,line,[other]);a.deepEqual(facts.map(f=>f.kind),kinds,fen);
  for(const fact of facts){
   a(fact.squares.every(s=>/^[a-h][1-8]$/.test(s)));
   if(fact.kind==='denial')a(!C.legal(C.move(p,best)).some(m=>C.key(m)===fact.reply));
   if(fact.kind==='contested')a(C.legal(C.move(C.move(p,best),fact.reply)).some(m=>C.key(m)===fact.counter));
   if(fact.kind==='restriction'){
    const after=C.move(p,best),before=C.move(p,alt[0]);a(fact.lost.every(u=>C.legal(before).some(m=>C.key(m)===u)&&!C.legal(after).some(m=>C.key(m)===u)));
   }
  }
 }
 const p=C.parse(checks[0][0]),best={type:'cp',score:100,depth:18,pv:['f4d3']},after={type:'cp',score:100,depth:18,pv:['d4d3']};
 const coach=T.moveCoach(C,p,'f4h5',best,after,T.reviewClassification(best,after,'f4h5'));
 a.match(coach.message,/Nd3 impede essa resposta específica/);a.match(T.positionCoach(C,p,best).message,/peão passado adversário/);
 a.deepEqual(T.strategyReport(C,p,{pv:['a1a8']},[]),[]);
 a.equal(T.strategicFeatures(C,p,-p.t).mobility,null);
 // Check response is a tactical necessity, not a quiet prophylactic manoeuvre.
 const checked=C.parse('4k3/8/8/8/8/8/4r3/4K3 w - - 0 1');a.deepEqual(T.strategyReport(C,checked,{pv:['e1e2']},[]),[]);
 console.log('Prophylaxis: legal denial, mirrored blockade, contested advance, pin restriction, supported outpost and false-positive rejection passed');
}

// Verify multi-move plans, both colors, missing evidence, and adaptive precision.
{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const cases=[
 ['4k3/7p/8/8/8/8/8/N3K3 w - - 0 1',['a1b3','h7h6','b3c5','h6h5'],'maneuver'],
 ['n3k3/8/8/8/8/8/7P/4K3 b - - 0 1',['a8b6','h2h3','b6c4','h3h4'],'maneuver'],
 ['4k3/8/8/8/3p1N2/8/8/4K3 w - - 0 1',['f4d3','e8d7','e1d2','d7c6'],'persistentBlockade'],
 ['4k3/8/4p3/8/8/8/8/4K3 w - - 0 1',['e1d2','e6e5'],'none'],
 ['4k3/8/3p4/8/4P3/8/8/4K3 w - - 0 1',['e4e5','e8f7'],'break'],
 ['4k3/8/3p4/8/4P3/8/8/4K3 w - - 0 1',['e4e5'],'none'],
 ];
 for(const [fen,pv,kind] of cases){
  const p=C.parse(fen),line={type:'cp',score:20,depth:18,pv},plan=T.planReport(C,p,line);
  if(kind==='none')a.equal(plan.length,0,fen);else a(plan.some(f=>f.kind===kind),fen);
  for(const f of plan)a(f.squares.every(s=>/^[a-h][1-8]$/.test(s)));
  a.deepEqual(T.planReport(C,p,{...line,type:'mate'}),[]);
 }
 const p=C.parse(cases[0][0]),line={type:'cp',score:20,depth:18,pv:cases[0][1]};
 a.deepEqual(T.planReport(C,p,{...line,pv:['a1b3','h7h6','b3a1','h6h5']}),[]);
 a.deepEqual(T.planReport(C,p,{...line,pv:['a1b3','h7h6','a1h8','h6h5']}),[]);
 const plan=T.planReport(C,p,line).find(f=>f.kind==='maneuver');
 a.equal(plan.before,2);a.equal(plan.after,8);a.deepEqual(plan.sequence,['a1b3','b3c5']);
 const now=Date.now(),history=Array.from({length:12},(_,i)=>({puzzle:{id:'p'+i,themes:i<6?'defensiveMove':'quietMove'},time:new Date(now-i*1000).toISOString(),ok:i>=6}));
 const adaptive=T.adaptiveCoachPlan(history,60,now);
 a.equal(adaptive.plan[0].name,'Defesa');a.deepEqual(adaptive.plan[0].tags,['defensiveMove']);a.equal(adaptive.plan[0].reason[0].n,6);
 console.log('Multi-move plans: mirrored maneuvers, durable blockade, specific pawn break, invalid/short lines, and targeted adaptive themes passed');
}

// Karpov–Unzicker, Nice 1974, before 24.Ba7. Reference: Karpov's own
// annotations (1978), translated by Douglas Griffin:
// https://dgriffinchess.wordpress.com/wp-content/uploads/2021/09/karpov-unzicker-21st-olympiad-nice-1974.pdf
// The game continuation is factual move data, not a Stockfish PV or score.
{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const fen='r1rq1bk1/1n1b1p1p/3p1np1/1p1Pp3/1Pp1P3/2P1BNNP/R2Q1PP1/1B2R1K1 w - - 0 24';
 const pv=['e3a7','f6e8','b1c2','e8c7','e1a1','d8e7','c2b1','d7e8','g3e2','b7d8'];
 const p=C.parse(fen),line={type:'cp',score:0,depth:18,pv};
 const fact=T.strategyReport(C,p,line).find(f=>f.kind==='fileInterference');a(fact);
 a.equal(fact.capture,'a8a7');a.equal(fact.counter,'a2a7');
 a(C.legal(C.move(C.move(p,pv[0]),fact.capture)).some(m=>C.key(m)===fact.counter));
 const plan=T.planReport(C,p,line).find(f=>f.kind==='reinforceFile');a(plan);a.equal(plan.entry,'e1a1');a.deepEqual(plan.rooks.sort(),['a1','a2']);
 const without=C.parse(fen.replace('R2Q1PP1','3Q1PP1'));a(!T.strategyReport(C,without,line).some(f=>f.kind==='fileInterference'));
 a(!T.planReport(C,p,{...line,pv:pv.slice(0,4)}).some(f=>f.kind==='reinforceFile'));
 const flip=s=>s.replace(/[a-zA-Z]/g,c=>c===c.toLowerCase()?c.toUpperCase():c.toLowerCase());
 const mirror=fen.split(' ')[0].split('/').reverse().map(flip).join('/')+' b - - 0 24';
 const mirrorUci=u=>u.replace(/[1-8]/g,n=>String(9-Number(n)));
 const black=C.parse(mirror),blackLine={...line,pv:pv.map(mirrorUci)};
 const f=T.strategyReport(C,black,blackLine).find(f=>f.kind==='fileInterference');a(f);a.equal(f.blocker,'a2');
 a(T.planReport(C,black,blackLine).some(f=>f.kind==='reinforceFile'));
 console.log('Annotated historical reference: Karpov Ba7 file interposition, legal exchange and subsequent rook doubling verified, including mirrored/negative cases');
}

// Counterplay beyond the PV: concrete quiet resources, both colors and negative cases.
{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 const fixtures=[
  ['4k3/8/8/8/3p4/8/1N6/4K3 w - - 0 1','b2d3','e1f1','d4d3','passedAdvance'],
  ['4k3/8/8/4p3/8/3P4/5N2/4K3 w - - 0 1','f2e4','e1f1','e5e4','pawnBreak'],
  ['r3k3/8/8/8/8/8/1N6/7K w - - 0 1','b2a4','h1g1','a8a2','seventhRank']
 ];
 const mirror=u=>u.replace(/[1-8]/g,n=>String(9-Number(n)));
 for(const [fen,best,other,reply,kind] of fixtures)for(const flip of [false,true]){
  const f=flip?fen.split(' ')[0].split('/').reverse().map(r=>r.replace(/[a-zA-Z]/g,c=>c===c.toLowerCase()?c.toUpperCase():c.toLowerCase())).join('/')+' b - - 0 1':fen;
  const [b,o,r]=[best,other,reply].map(u=>flip?mirror(u):u),p=C.parse(f),line={type:'cp',depth:18,score:20,pv:[b]},alt={...line,pv:[o]};
  const fact=T.counterplayReport(C,p,line,[line,alt]).find(x=>x.reply===r);
  a(fact,f);a.equal(fact.kind,kind);a(C.legal(C.move(p,o)).some(m=>C.key(m)===r));a(!C.legal(C.move(p,b)).some(m=>C.key(m)===r));
  a.deepEqual(T.counterplayReport(C,p,line,[line,{...alt,depth:17}]),[]);
  a.deepEqual(T.counterplayReport(C,p,line,[line]),[]);
  a.deepEqual(T.counterplayReport(C,p,line,[{...alt,pv:['a9a8']}]),[]);
  a.deepEqual(T.counterplayReport(C,p,{...line,type:'mate'},[alt]),[]);
 }
 console.log('Prophylaxis beyond PV: passed pawn, pawn break, seventh rank, mirrored and invalid/no-comparison cases passed');
}
{
 const T=require('./training.js'),a=require('node:assert/strict');
 const row=(loss,side=1,extra={})=>({loss,side,weight:1,number:1,san:'e4',kind:'mistake',...extra});
 const rows=[row(.12),row(.9,1,{provisional:true}),row(.3),row(.4,-1),row(.07),row(.1),row(.98,1,{forced:true}),row(.02)];
 a.deepEqual(T.criticalMoments(rows,1).map(x=>x.ply),[3,1,6]);
 a.deepEqual(T.criticalMoments(rows,-1).map(x=>x.ply),[4]);
 console.log('Critical moments: ranked per color, excluding forced and provisional evaluations');
}
{
 const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
 for(const [fen,pv] of [['4k3/4r2p/8/8/8/8/P3R3/4K3 w - - 0 1',['e2e7','e8e7']],['4k3/p3r3/8/8/8/8/4R2P/4K3 b - - 0 1',['e7e2','e1e2']]]){
  const p=C.parse(fen),line={type:'cp',score:0,depth:18,pv},fact=T.planReport(C,p,line).find(f=>f.kind==='pawnEnding');
  a(fact,fen);a.equal(fact.white,1);a.equal(fact.black,1);a(!T.planReport(C,p,{...line,pv:pv.slice(0,1)}).some(f=>f.kind==='pawnEnding'));
 }
 const p=C.parse('4k3/8/8/3r4/3P4/8/P5PP/2B1KB2 w - - 0 20'),facts=T.positionOverview(C,p).facts;
 a.match(facts.find(x=>x.label==='Estrutura de peões').text,/3 ilhas de peões/);
 a.match(facts.find(x=>x.label==='Estrutura de peões').text,/sob pressão geométrica: d4/);
 a.match(facts.find(x=>x.label==='Posicionamento e atividade').text,/par de bispos/);
 console.log('Strategic structure: islands, isolated pawn under pressure, bishop pair and conversion into pawn endings verified');
}

// Shared evaluation scale and offline recognition of a game's actual opening.
{
 const recognize=pgn=>T.detectReviewOpening(C,T.parseReviewPGN(pgn,C,f),f);
 assert.equal(recognize('1. e4 c5').eco,'B20');
 assert.equal(recognize('1. e4 e5 (1...c5) 2. Nf3 Nc6 3. Bb5').label,'Abertura Espanhola');
 assert.equal(recognize('1. d4 d5 2. c4').label,'Gambito da Dama');
 assert.equal(recognize('1. Nf3 d5 2. d4 Nf6').source,'transposition');
 assert.equal(recognize('[FEN "4k3/8/8/8/8/8/8/4K3 w - - 0 1"]\n1. Kd2'),null);
 assert.equal(recognize('*'),null);
 const w=C.parse(f),b=C.move(w,'e2e4');
 assert(T.evaluationBar(w,{type:'cp',score:200}).white>75);
 assert(T.evaluationBar(b,{type:'cp',score:200}).white<25);
 assert.equal(T.evaluationBar(b,{type:'cp',score:-200}).text,'+2.00');
 assert.equal(T.evaluationBar(w,{type:'cp',score:0}).white,50);
 assert.equal(T.evaluationBar(w,{type:'mate',score:0}).white,0);
 assert.equal(T.evaluationBar(b,{type:'mate',score:0}).white,100);
 assert.equal(T.evaluationBar(b,{type:'mate',score:2}).white,0);
 assert.equal(T.evaluationBar(w,{type:'mate',score:2}).white,100);
 assert.equal(T.evaluationBar(w,null).white,null);
 assert.equal(T.evaluationBar(w,{type:'cp',score:NaN}).white,null);
 console.log('Review opening recognition and perspective-safe evaluation scale passed');
}
