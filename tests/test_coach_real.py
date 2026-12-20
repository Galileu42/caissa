"""End-to-end coach audit: use real Stockfish evaluations, independent python-chess legality, and the shipped JS coach."""
import json
import subprocess
import sys
from pathlib import Path
import chess
import chess.pgn
import io
import random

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

def audit_generated_positions():
    # Deterministic independently legal positions, not annotated master games.
    rng=random.Random(20261210)
    positions=[]
    for game in range(60):
        board=chess.Board()
        for ply in range(1,151):
            if board.is_game_over():break
            board.push(rng.choice(list(board.legal_moves)))
            if ply%2 or len(positions)>=3000:continue
            if not board.is_game_over():
                tensions=[]
                for a in board.pieces(chess.PAWN,board.turn):
                    for b in board.pieces(chess.PAWN,not board.turn):
                        if b in board.attacks(a) and a in board.attacks(b):
                            tensions.append(chess.square_name(a)+' × '+chess.square_name(b))
                record={'fen':board.fen(),'moves':sorted(m.uci() for m in board.legal_moves),'check':board.is_check(),'tensions':tensions}
                # Sample legal counterplay branches independently of the JS rules.
                if len(positions)%10==0 and len(record['moves'])>=2 and not board.is_check():
                    a,b=record['moves'][:2]
                    branch=[]
                    for u in (a,b):
                        q=board.copy();q.push_uci(u)
                        legal=sorted(m.uci() for m in q.legal_moves)
                        item={'uci':u,'legal':legal,'replies':{}}
                        if legal:
                            r=legal[0];q.push_uci(r)
                            item['replies'][r]=sorted(m.uci() for m in q.legal_moves)
                        branch.append(item)
                    # Verify a counter-capture after the same reply in the preferred branch.
                    if branch[1]['legal']:
                        reply=branch[1]['legal'][0]
                        if reply in branch[0]['legal']:
                            q=board.copy();q.push_uci(a);q.push_uci(reply)
                            branch[0]['replies'][reply]=sorted(m.uci() for m in q.legal_moves)
                    record['branches']=branch
                positions.append(record)
        if len(positions)>=3000:break
    assert len(positions)==3000,len(positions)
    script=r"""
const C=require('./chess.js'),T=require('./training.js'),assert=require('node:assert/strict'),fs=require('node:fs');
const positions=JSON.parse(fs.readFileSync(0,'utf8'));let exposed=0,outposts=0,checks=0,comparisons=0,verified=0;
for(const row of positions){
 const p=C.parse(row.fen);
 assert.deepEqual(C.legal(p).map(C.key).sort(),row.moves,row.fen);
 assert.equal(C.checked(p),row.check,row.fen);
 const profile=T.positionalProfile(C,p),ideas=T.positionalIdeas(C,p);
 assert(Array.isArray(ideas)&&ideas.every(x=>typeof x==='string'&&x.length>0),row.fen);
 if(row.check){assert.equal(ideas.length,1);assert.match(ideas[0],/xeque/);checks++}
 for(const sq of profile.outposts){assert(['n','b'].includes(p.b[C.idx(sq)].toLowerCase()));assert.equal(C.side(p.b[C.idx(sq)]),p.t);outposts++}
 for(const x of profile.exposed){assert.equal(C.side(p.b[C.idx(x.square)]),p.t);exposed++}
 const d=T.positionCoach(C,p,null);assert(d.headline&&d.message);
 const overview=T.positionOverview(C,p);assert(overview.summary&&overview.facts.length===5,row.fen);
 const tensionText=overview.facts.find(x=>x.label==='Tensões e ameaças').text,reported=tensionText.match(/[a-h][1-8] × [a-h][1-8]/g)||[];
 assert.equal(reported.length,Math.min(4,row.tensions.length),row.fen);
 assert(reported.every(x=>row.tensions.includes(x)),row.fen);
 if(row.branches){
  const [best,other]=row.branches,reply=other.legal[0],report=T.strategyReport(C,p,{pv:[best.uci]},[{pv:[other.uci,reply].filter(Boolean)}]);
  comparisons++;
  for(const f of report){
   if(f.kind==='denial'){assert(other.legal.includes(f.reply)&&!best.legal.includes(f.reply),row.fen);verified++}
   if(f.kind==='restriction'){assert(f.lost.every(u=>other.legal.includes(u)&&!best.legal.includes(u)),row.fen);verified++}
   if(f.kind==='contested'){assert(other.legal.includes(f.reply)&&best.legal.includes(f.reply));assert(best.replies[f.reply].includes(f.counter),row.fen);verified++}
  }
 }


}
console.log(JSON.stringify({generated:positions.length,checks,outposts,exposed,comparisons,verified,scope:'Independent legal move parity and structural invariants; not master annotation quality'}));
"""
    subprocess.run(['node','-e',script],cwd=ROOT,input=json.dumps(positions),text=True,check=True)

def audit_forced_mates():
    # Final combination of the Opera Game and its color-reversed position.
    original=chess.Board('4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16')
    cases=[]
    for p,uci in [(original,'b3b8'),(original.mirror(),'b6b1')]:
        after=p.copy()
        after.push_uci(uci)
        first,second=engine.analyze_batch([p.fen(),after.fen()],18,3,threads=1,hash_mb=128)
        lines=first['lines']
        best,reply=lines[0],second['lines'][0]
        assert best['type']=='mate' and best['score']==2 and best['pv'][0]==uci,best
        assert reply['type']=='mate' and reply['score']==-1,reply
        for board,pv in ((p,best['pv']),(after,reply['pv'])):
            check=board.copy()
            for move in pv:check.push_uci(move)
            assert check.is_checkmate(),pv
        cases.append(dict(fen=p.fen(),move=uci,lines=lines,reply=reply))
    script=r"""
const assert=require('node:assert/strict'),C=require('./chess.js'),T=require('./training.js');
for(const x of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
 const p=C.parse(x.fen),best=x.lines[0];
 const options=T.reviewEvidence(C,p,x.move,x.lines,x.reply);
 const row=T.reviewClassification(best,x.reply,x.move,options);
 assert.equal(row.loss,0);assert.equal(row.provisional,false);
 assert.equal(T.reviewEvaluation(p,best),p.t===1?'+M2':'−M2');
 const end=best.pv.reduce((state,uci)=>C.move(state,uci),p);
 assert(C.mate(end));
 const coach=T.moveCoach(C,p,x.move,best,x.reply,row);
 assert.equal(coach.replyUci,x.reply.pv[0]);
 console.log('Stockfish mate in two',x.move,best.pv.join(' '),row.kind);
}
"""
    subprocess.run(['node','-e',script],cwd=ROOT,input=json.dumps(cases),text=True,check=True)

def audit_classic_strategy():
    # Use three bundled historical master games, not fabricated annotated positions.
    # The engine and python-chess verify legality; this does not assess human annotations.
    data=subprocess.check_output(['node','-e',"const T=require('./training.js');console.log(JSON.stringify(T.classicGames.map(x=>({title:x.title,pgn:T.classicPGN(x)}))))"],cwd=ROOT,text=True,encoding='utf-8')
    cases=[]
    for item in json.loads(data):
        game=chess.pgn.read_game(io.StringIO(item['pgn']))
        assert game and not game.errors,item['title']
        p=game.board()
        for ply,m in enumerate(game.mainline_moves(),1):
            p.push(m)
            if ply not in (6,12,18,24) or p.is_game_over():continue
            result=engine.analyze_batch([p.fen()],14,3,threads=1,hash_mb=128)[0]
            branches={}
            for line in result['lines']:
                if not line['pv']:continue
                q=p.copy()
                for u in line['pv']:
                    m=chess.Move.from_uci(u);assert m in q.legal_moves,(item['title'],u);q.push(m)
                q=p.copy();q.push_uci(line['pv'][0])
                branches[line['pv'][0]]=sorted(m.uci() for m in q.legal_moves)
            cases.append(dict(title=item['title'],fen=p.fen(),lines=result['lines'],branches=branches))
    assert len(cases)>=4,len(cases)
    script=r"""
const C=require('./chess.js'),T=require('./training.js'),a=require('node:assert/strict');
for(const x of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
 const p=C.parse(x.fen),f=T.strategyReport(C,p,x.lines[0],x.lines);
 for(const t of f){
  if(t.kind==='denial')a(x.branches[t.alternative].includes(t.reply)&&!x.branches[t.preferred].includes(t.reply));
  if(t.kind==='restriction')a(t.lost.every(u=>x.branches[t.alternative].includes(u)&&!x.branches[t.preferred].includes(u)));
 }
 console.log(JSON.stringify({game:x.title,fen:x.fen,plan:f.map(v=>v.text)}));
}
console.log('Historic master-game sample: legal engine lines and coach evidence verified.');
"""
    subprocess.run(['node','-e',script],cwd=ROOT,input=json.dumps(cases),text=True,check=True)


def audit_plan_evidence():
    # The JS report is checked against the independent python-chess board,
    # including a deterministic sample of non-Stockfish continuations. Their
    # scores are fixture values, not empirical chess-strength estimates.
    fixtures=[
        ('4k3/7p/8/8/8/8/8/N3K3 w - - 0 1',['a1b3','h7h6','b3c5','h6h5'],'maneuver'),
        ('n3k3/8/8/8/8/8/7P/4K3 b - - 0 1',['a8b6','h2h3','b6c4','h3h4'],'maneuver'),
        ('4k3/8/8/8/3p1N2/8/8/4K3 w - - 0 1',['f4d3','e8d7','e1d2','d7c6'],'persistentBlockade'),
        ('4k3/8/3p4/8/4P3/8/8/4K3 w - - 0 1',['e4e5','e8f7'],'break'),
    ]
    rng=random.Random(24)
    for _ in range(120):
        p=chess.Board()
        for __ in range(rng.randrange(8,60)):
            if p.is_game_over():break
            p.push(rng.choice(list(p.legal_moves)))
        if p.is_game_over():continue
        q=p.copy();pv=[]
        for __ in range(10):
            if q.is_game_over():break
            m=rng.choice(list(q.legal_moves));pv.append(m.uci());q.push(m)
        fixtures.append((p.fen(),pv,None))
    script=r"""
const C=require('./chess.js'),T=require('./training.js'),fs=require('node:fs');
const cases=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(cases.map(([fen,pv])=>T.planReport(C,C.parse(fen),{type:'cp',score:20,depth:18,pv}))));
"""
    results=json.loads(subprocess.check_output(['node','-e',script],cwd=ROOT,input=json.dumps(fixtures),text=True,encoding='utf-8'))
    count={}
    for (fen,pv,required),facts in zip(fixtures,results,strict=True):
        start=chess.Board(fen);side=start.turn;boards=[start.copy()];q=start.copy()
        for uci in pv:
            q.push_uci(uci);boards.append(q.copy())
        if required:assert any(f['kind']==required for f in facts),(fen,facts)
        for fact in facts:
            kind=fact['kind'];count[kind]=count.get(kind,0)+1
            if kind=='maneuver':
                origin=chess.parse_square(fact['origin']);end=chess.parse_square(fact['endpoint'])
                last=boards[fact['plies']]
                assert start.piece_at(origin)==last.piece_at(end)
                assert len(start.attacks(origin)&~start.occupied_co[side])==fact['before']
                assert len(last.attacks(end)&~last.occupied_co[side])==fact['after']
                assert fact['after']-fact['before']>=3
            elif kind=='persistentBlockade':
                blocker=chess.parse_square(fact['blocker']);pawn=chess.parse_square(fact['pawn'])
                for b in boards[1:fact['plies']+1]:
                    assert b.color_at(blocker)==side and b.piece_at(pawn)==chess.Piece(chess.PAWN,not side)
                    assert pawn+(-8 if side else 8)==blocker
            elif kind=='break':
                i=fact['index'];b=boards[i];m=chess.Move.from_uci(fact['move']);target=chess.parse_square(fact['target'])
                assert m.uci()==pv[i] and target not in b.attacks(m.from_square)
                assert b.piece_at(m.from_square)==chess.Piece(chess.PAWN,side)
                assert boards[i+1].piece_at(target)==chess.Piece(chess.PAWN,not side)
                assert target in boards[i+1].attacks(m.to_square)
            elif kind=='compensation':
                def material(board):
                    return sum(value*(len(board.pieces(piece,side))-len(board.pieces(piece,not side))) for piece,value in [(chess.PAWN,1),(chess.KNIGHT,3),(chess.BISHOP,3),(chess.ROOK,5),(chess.QUEEN,9)])
                assert material(start)==fact['initial'] and material(boards[fact['plies']])==fact['last']
                assert fact['initial']-fact['last']>=2
    print(json.dumps({'plan_cases':len(fixtures),'verified_facts':count,'scope':'Independent geometric and legal evidence, not human grandmaster annotation'}))

def audit_karpov_reference():
    # Human reference: Karpov's annotation describes the bishop shielding the
    # assembly of pieces on the queenside. Compare that motif, not engine rank.
    # https://dgriffinchess.wordpress.com/wp-content/uploads/2021/09/karpov-unzicker-21st-olympiad-nice-1974.pdf
    fen='r1rq1bk1/1n1b1p1p/3p1np1/1p1Pp3/1Pp1P3/2P1BNNP/R2Q1PP1/1B2R1K1 w - - 0 24'
    pv=['e3a7','f6e8','b1c2','e8c7','e1a1','d8e7','c2b1','d7e8','g3e2','b7d8']
    p=chess.Board(fen);assert p.is_valid()
    q=p.copy();boards=[q.copy()]
    for u in pv:
        m=chess.Move.from_uci(u);assert m in q.legal_moves
        q.push(m);boards.append(q.copy())
    assert chess.A2 in p.attacks(chess.A8)
    assert chess.A2 not in boards[1].attacks(chess.A8)
    assert chess.A7 in boards[1].attacks(chess.A8)
    q=boards[1].copy();q.push_uci('a8a7');assert chess.Move.from_uci('a2a7') in q.legal_moves
    assert boards[-1].piece_at(chess.A1)==chess.Piece(chess.ROOK,chess.WHITE)
    assert boards[-1].piece_at(chess.A2)==chess.Piece(chess.ROOK,chess.WHITE)
    script="""const C=require('./chess.js'),T=require('./training.js'),[fen,pv]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));const p=C.parse(fen),l={type:'cp',score:0,depth:18,pv};console.log(JSON.stringify([T.strategyReport(C,p,l),T.planReport(C,p,l)]));"""
    facts,plans=json.loads(subprocess.check_output(['node','-e',script],cwd=ROOT,input=json.dumps([fen,pv]),text=True))
    assert any(f['kind']=='fileInterference' and f['counter']=='a2a7' for f in facts)
    assert any(f['kind']=='reinforceFile' and set(f['rooks'])=={'a1','a2'} for f in plans)
    print('Karpov–Unzicker 1974: annotated strategic motif, legal response and rook doubling corroborated; fixture score not engine evidence.')

def audit_counterplay_resources():
    fixtures=[
        ('4k3/8/8/8/3p4/8/1N6/4K3 w - - 0 1','b2d3','e1f1','d4d3','passedAdvance'),
        ('4k3/8/8/4p3/8/3P4/5N2/4K3 w - - 0 1','f2e4','e1f1','e5e4','pawnBreak'),
        ('r3k3/8/8/8/8/8/1N6/7K w - - 0 1','b2a4','h1g1','a8a2','seventhRank'),
    ]
    cases=[]
    for fen,best,other,reply,kind in fixtures:
        for mirrored in (False,True):
            p=chess.Board(fen)
            def mirror(u):
                m=chess.Move.from_uci(u)
                return chess.Move(chess.square_mirror(m.from_square),chess.square_mirror(m.to_square)).uci()
            b,o,r=(tuple(map(mirror,(best,other,reply))) if mirrored else (best,other,reply))
            if mirrored:p=p.mirror()
            assert p.is_valid()
            a=p.copy();a.push_uci(o);q=p.copy();q.push_uci(b)
            m=chess.Move.from_uci(r)
            assert m in a.legal_moves and m not in q.legal_moves
            assert not a.is_capture(m) and not a.gives_check(m)
            cases.append([p.fen(),b,o,r,kind])
    script=r'''
const C=require('./chess.js'),T=require('./training.js'),assert=require('node:assert/strict');
for(const [fen,b,o,r,kind] of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
 const p=C.parse(fen),line={type:'cp',score:10,depth:18,pv:[b]},alt={...line,pv:[o]};
 const fact=T.counterplayReport(C,p,line,[alt]).find(x=>x.reply===r);
 assert(fact,fen);assert.equal(fact.kind,kind);
}
console.log('Independent legal verification: six counterplay resources in both colors passed');
'''
    subprocess.run(['node','-e',script],cwd=ROOT,input=json.dumps(cases),text=True,check=True)

if __name__=='__main__':
    if sys.platform=='win32':engine.install_windows()
    try:
        audit()
        audit_forced_mates()
        audit_generated_positions()
        audit_classic_strategy()
        audit_plan_evidence()
        audit_karpov_reference()
        audit_counterplay_resources()
    finally:engine.close_session()
