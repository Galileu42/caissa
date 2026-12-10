"""End-to-end coach audit: use real Stockfish evaluations, independent python-chess legality, and the shipped JS coach."""
import json
import subprocess
import sys
from pathlib import Path
import chess

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import engine

def audit():
    cases=[]
    base=chess.Board('1r4k1/8/1p1R4/8/8/8/8/6K1 w - - 0 1')
    for label,board,uci,expected in (
        ('white rook loss',base,'d6b6','capture'),
        ('black rook loss',base.mirror(),'d3b3','capture'),
        ('opening development',chess.Board(),'g1f3','opening'),
        ('passed pawn endgame',chess.Board('4k3/8/4P3/8/8/8/8/4K3 w - - 0 1'),'e6e7','passed'),
    ):
        move=chess.Move.from_uci(uci)
        assert board.is_valid() and move in board.legal_moves,label
        after=board.copy();after.push(move)
        values=engine.analyze_batch([board.fen(),after.fen()],16,3,threads=1,hash_mb=128)
        before,reply=[x['lines'][0] for x in values]
        for position,line in ((board,before),(after,reply)):
            check=position.copy()
            for u in line['pv']:
                m=chess.Move.from_uci(u)
                assert m in check.legal_moves,(label,u)
                check.push(m)
        cases.append(dict(label=label,fen=board.fen(),uci=uci,before=before,after=reply,expected=expected))
    script=r"""
const assert=require('node:assert/strict'),fs=require('node:fs');
const C=require('./chess.js'),T=require('./training.js');
const cases=JSON.parse(fs.readFileSync(0,'utf8'));
for(const x of cases){
 const p=C.parse(x.fen),m=C.legal(p).find(m=>C.key(m)===x.uci);
 assert(m,x.label);
 const row=T.reviewClassification(x.before,x.after,x.uci);
 const coach=T.moveCoach(C,p,x.uci,x.before,x.after,row);
 assert(coach&&coach.message&&coach.reply,x.label);
 assert.equal(coach.replyUci,x.after.pv[0],x.label);
 if(x.expected==='capture'){
  assert(['blunder','mistake','miss','inaccuracy'].includes(row.kind),x.label+' '+row.kind);
  assert.match(coach.message,/torre em b[36]|material a menos/,x.label);
 }
 if(x.expected==='passed'){
  assert(T.positionalIdeas(C,p).some(t=>t.includes('passado')),x.label);
  assert(!T.positionalIdeas(C,p).some(t=>t.includes('Na abertura')),x.label);
 }
 if(x.expected==='opening')assert(coach.facts.some(t=>t.includes('peças menores')),x.label);
 console.log(JSON.stringify({case:x.label,kind:coach.kind,message:coach.message,facts:coach.facts,best:coach.best,reply:coach.reply}));
}
for(const [uci,pattern] of [['g6g7',/Xeque-mate/],['g6f7',/afogamento/]]){
 const p=C.parse('7k/8/5KQ1/8/8/8/8/8 w - - 0 1');
 const d=T.moveCoach(C,p,uci,null,null,null);assert.match(d.message,pattern);console.log(d.message);
}
const checked=C.parse('4k3/8/8/8/8/8/4r3/4K3 w - - 0 1');
assert.equal(T.positionalIdeas(C,checked).length,1);
assert.match(T.positionalIdeas(C,checked)[0],/xeque/);
console.log('Coach audit: four real engine cases, mate, stalemate, and check priority passed');
"""
    subprocess.run(['node','-e',script],cwd=ROOT,input=json.dumps(cases),text=True,check=True)

if __name__=='__main__':
    if sys.platform=='win32':engine.install_windows()
    try:audit()
    finally:engine.close_session()
