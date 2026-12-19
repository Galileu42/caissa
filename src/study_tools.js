
// v1.27 — study tools, standalone source bundled for legacy updater compatibility.
(function(root){
 const T=root.Training;
 T.repertoireGaps=function(C,start,entries,side,fen,observed){
  const p=C.parse(fen),known=new Set(T.repertoireContinuations(C,start,entries,side,fen).map(x=>x.uci)),legal=new Map(C.legal(p).map(m=>[C.key(m),m]));
  return (Array.isArray(observed)?observed:[]).filter(x=>legal.has(x.uci)&&Number.isFinite(x.n)&&x.n>0&&!known.has(x.uci)).sort((a,b)=>b.n-a.n).map(x=>({uci:x.uci,n:x.n,san:C.san(p,legal.get(x.uci))}));
 };
 T.tablebaseMoveResult=function(data,uci){
  const score={loss:-2,'blessed-loss':-1,draw:0,'cursed-win':1,win:2},m=data?.moves?.find(x=>x.uci===uci),before=score[data?.category],after=m&&score[m.category];
  if(!Number.isFinite(before)||!Number.isFinite(after))return null;
  return {before,after:-after||0,preserved:-after>=before};
 };
 T.clockCredit=function(last,now){const n=now-last;return Number.isFinite(n)&&n>=0&&n<=15000?n:0};
 const previous=T.strategicChanges;
 T.strategicChanges=function(C,p,q){const result=previous(C,p,q),side=p.t,a=T.strategicFeatures(C,p,side),b=T.strategicFeatures(C,q,side);if(Number.isFinite(a.mobility)&&Number.isFinite(b.mobility)&&Math.abs(b.mobility-a.mobility)>=3)result.push('Mobilidade legal: '+a.mobility+' → '+b.mobility+' lances (indicador, não avaliação).');return result};
})(typeof window!=='undefined'?window:globalThis);
if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 const day=$('coachDayProgress');
 if(day){
  const timer=el('section','','storage-location');timer.id='coachStudyTimer';
  const clock=el('strong','00:00','coach-clock'),hint=el('p','Inicie ao estudar. Pausa ao ocultar a janela; não soma automaticamente ao checklist.','muted'),toggle=el('button','Iniciar','primary');timer.append(el('h3','Cronômetro de estudo'),clock,hint,toggle);day.after(timer);
  let running=false,last=0,dirty=0,activeDate='';
  const dateKey=()=>{const d=new Date();return [d.getFullYear(),d.getMonth()+1,d.getDate()].join('-')};
  function store(){const seconds=Math.floor(dirty/1000);if(!seconds)return;const a=academyData();if(a.studyClock?.date!==activeDate)a.studyClock={date:activeDate,seconds:0};a.studyClock.seconds=Math.min(86400,Math.max(0,Number(a.studyClock.seconds)||0)+seconds);dirty%=1000;save()}
  function draw(){const a=academyData(),base=a.studyClock?.date===dateKey()?Number(a.studyClock.seconds)||0:0,n=Math.floor(base+(running&&activeDate===dateKey()?dirty/1000:0));clock.textContent=String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');toggle.textContent=running?'Pausar':'Iniciar'}
  function tick(){if(!running)return;const now=performance.now();if(activeDate!==dateKey()){pause();return}dirty+=Training.clockCredit(last,now);last=now;if(dirty>=30000)store();draw()}
  function pause(){if(!running)return;running=false;if(activeDate===dateKey())dirty+=Training.clockCredit(last,performance.now());store();dirty=0;draw()}
  toggle.onclick=()=>{if(document.body.classList.contains('profile-loading'))return;if(running){pause();return}activeDate=dateKey();dirty=0;last=performance.now();running=true;draw()};
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});window.addEventListener('pagehide',pause);setInterval(()=>{if(running)tick();else if(!timer.closest('[hidden]'))draw()},1000);draw();
 }
 const rep=$('openingRepertoire');
 if(rep){
  const panel=el('details','','storage-location');panel.id='repertoireGapAudit';panel.append(el('summary','Auditar lacunas do repertório'));
  const side=el('select');for(const [v,n] of [[1,'Brancas'],[-1,'Pretas']]){const o=el('option',n);o.value=String(v);side.append(o)}side.setAttribute('aria-label','Minha cor');
  const line=el('input');line.placeholder='Ex.: e4 e5 Nf3';line.setAttribute('aria-label','Linha de abertura a auditar');
  const run=el('button','Comparar com acervo indexado'),output=el('div');output.setAttribute('role','status');panel.append(el('p','Continuações observadas que não constam nas suas linhas salvas. Uma lacuna não significa que o lance seja bom.','muted'),side,line,run,output);rep.prepend(panel);
  run.onclick=async()=>{run.disabled=true;output.textContent='Consultando índice local…';try{const text=line.value.trim(),g=text?Training.parseReviewPGN(text,C,START_FEN):null,p=g?g.positions.at(-1):C.parse(START_FEN);if(g&&C.fen(g.positions[0])!==START_FEN)throw Error('Use uma linha a partir da posição inicial.');const color=Number(side.value),d=await api('/api/catalogue/explorer',{fen:C.fen(p)}),gaps=Training.repertoireGaps(C,START_FEN,academyData().repertoire,color,C.fen(p),d.moves);output.replaceChildren(el('p',(p.t===color?'Suas opções ainda não salvas':'Respostas adversárias ainda não cobertas')+' · '+(d.moves?.length||0)+' continuações observadas','muted'));if(!d.moves?.length)output.append(el('p','Nenhum dado indexado nesta posição. Ative o índice de posições na Biblioteca.'));else if(!gaps.length)output.append(el('p','Todas as continuações retornadas estão cobertas.'));for(const x of gaps){const row=el('div','','skill-priority-row');row.append(el('strong',x.san),el('span',x.n+' partidas'),el('small',x.uci,'muted'));output.append(row)}}catch(e){output.textContent=e.message}finally{run.disabled=false}};
 }
 const endings=$('endingReviewQueue');
 if(endings){
  const panel=el('details','','storage-location');panel.id='syzygyMoveDrill';panel.append(el('summary','Teste objetivo de finais · Syzygy'));
  const lesson=el('select');for(const [i,x] of Training.endingLessons.entries()){const o=el('option',x.name);o.value=String(i);lesson.append(o)}lesson.setAttribute('aria-label','Posição de final');
  const board=el('div','','board');board.style.maxWidth='320px';const moves=el('select');moves.setAttribute('aria-label','Seu lance');const check=el('button','Conferir lance offline'),result=el('p','','muted');result.setAttribute('role','status');panel.append(el('p','Escolha um lance e confira se preserva o resultado WDL teórico. DTZ e a regra dos 50 lances podem exigir análise adicional.','muted'),lesson,board,moves,check,result);endings.after(panel);
  function reset(){const x=Training.endingLessons[Number(lesson.value)],p=C.parse(x.fen);academyBoard(board,p);moves.replaceChildren();for(const m of C.legal(p)){const o=el('option',C.san(p,m));o.value=C.key(m);moves.append(o)}result.textContent=''}
  lesson.onchange=reset;panel.ontoggle=()=>{if(panel.open)reset()};check.onclick=async()=>{const x=Training.endingLessons[Number(lesson.value)],uci=moves.value;if(!uci)return;check.disabled=true;lesson.disabled=true;moves.disabled=true;result.textContent='Consultando tabelas locais…';try{const d=await api('/api/study/tablebase',{fen:x.fen,online:false}),r=Training.tablebaseMoveResult(d,uci);if(!r){result.textContent='Resultado indisponível para este lance.';return}const names={'-2':'derrota','-1':'derrota abençoada',0:'empate',1:'vitória condicionada',2:'vitória'};result.textContent=(r.preserved?'Resultado preservado. ':'Resultado piorou. ')+names[r.before]+' → '+names[r.after]+' · WDL Syzygy.';const a=academyData();a.endingReviews=a.endingReviews||{};a.endingReviews[x.name]=Training.fsrsReview(a.endingReviews[x.name]||{},r.preserved?3:1);save();academyRender()}catch(e){result.textContent=e.message}finally{check.disabled=false;lesson.disabled=false;moves.disabled=false}};reset();
 }
});


if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',()=>{
 const hint=$('reviewBoardHint');if(!hint)return;
 const panel=el('details','','storage-location');panel.id='uciEngineComparison';panel.append(el('summary','Comparar dois motores UCI'));
 const run=el('button','Comparar posição atual'),output=el('div');output.setAttribute('role','status');panel.append(el('p','Comparação separada de 5 segundos por motor, 1 thread cada, sem mudar a revisão principal. Instale manualmente um motor UCI confiável com nome secondary-uci.exe (Windows) ou secondary-uci (Linux) na pasta do Stockfish.','muted'),run,output);hint.after(panel);
 run.onclick=async()=>{if(reviewBusy||analysisRunning||practiceEvaluating||enginePracticeSide){output.textContent='Encerre as outras buscas primeiro.';return}const p=reviewLivePos();if(!p)return;const fen=C.fen(p);run.disabled=true;output.textContent='Comparando a posição nos dois motores…';try{const d=await api('/api/analyze/compare',{fen,depth:Number($('reviewDepth').value)});if(C.fen(reviewLivePos())!==fen){output.textContent='A posição mudou; execute novamente.';return}output.replaceChildren(el('p','Perspectiva do lado a jogar. Escalas de avaliação diferentes não são diretamente equivalentes.','muted'));for(const x of d.engines){const line=el('div','','storage-location');line.append(el('strong',x.name||x.label));if(x.error)line.append(el('p',x.error));else{let pos=p,san=[];for(const u of x.pv){const m=C.legal(pos).find(z=>C.key(z)===u);if(!m)break;san.push(C.san(pos,m));pos=C.apply(pos,m)}line.append(el('p','Profundidade '+(x.depth??'—')+' · '+(x.mate!==null?'Mate '+x.mate:x.cp===null?'Sem avaliação':(x.cp/100).toFixed(2))+' · '+san.join(' ')))}output.append(line)}}catch(e){output.textContent=e.message}finally{run.disabled=false}};
});
