const assert=require('assert'),T=require('./training.js'),C=require('./chess.js');
const p={id:'a',rating:1200,themes:'fork knightMove'};const s=T.setup({rating:1200,history:[]});let now=Date.now();
T.update(s,p,false,now);assert(s.rating<1200);assert(s.skills.fork.rating<1200);assert.equal(T.due(s,now).length,0);assert.equal(T.due(s,now+600000).length,1);
T.update(s,p,true,now+600000);assert.equal(s.cards.a.interval,1);T.update(s,p,true,now+86400000);assert.equal(s.cards.a.interval,3);T.update(s,p,true,now+4*86400000);assert(s.cards.a.interval>=6);assert.equal(s.skills.fork.n,4);assert.equal(s.skills.knightMove.wins,3);assert.equal(T.range(s,['fork']).length,2);
let f='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';assert.equal(C.fen(C.parse(f)),f);assert.equal(C.fen(C.move(C.parse(f),'e2e4')),'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1');
const old=T.setup({history:[{puzzle:p,ok:false,time:new Date(now).toISOString()}],rating:1188});assert.equal(old.rating,1188);assert.equal(old.skills.fork.n,1);console.log('Rating independente, migração, revisão espaçada, faixa adaptativa e FEN OK');
