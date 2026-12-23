const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'caissa-experience-'));
for(const f of ['server.py','engine.py','updates.py','launcher.py','index.html','app.js','chess.js','training.js','style.css','demo.csv','version.json'])fs.copyFileSync(path.resolve(f),path.join(dir,f));
const url='http://127.0.0.1:18766',proc=spawn('python',['server.py','--no-browser','--no-auto-import','--port','18766'],{cwd:dir,stdio:'ignore'});
let browser;
(async()=>{try{
 for(let i=0;i<100;i++){try{if((await fetch(url+'/api/status')).ok)break}catch{}await new Promise(r=>setTimeout(r,100))}
 browser=await chromium.launch({headless:true,...(process.env.CAISSA_CHROMIUM?{executablePath:process.env.CAISSA_CHROMIUM}:{}),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1280,height:800}});
 async function waitForCondition(predicate){const end=Date.now()+15000;while(Date.now()<end){if(await page.evaluate(predicate))return;await page.waitForTimeout(100)}throw Error('Condição de análise não atingida');}const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.addInitScript(()=>{
  window.playedAudio=[];
  class AudioMock{constructor(){this.sampleRate=44100;this.state='running';this.destination={}}createBuffer(channels,length,sampleRate){const a=new Float32Array(length);return{getChannelData:()=>a,length,sampleRate}}createBufferSource(){return{connect(){},disconnect(){},start(){const samples=this.buffer.getChannelData(0);window.playedAudio.push({length:samples.length,sampleRate:this.buffer.sampleRate,peak:Math.max(...samples.map(Math.abs)),sum:samples.reduce((a,b)=>a+Math.abs(b),0)});this.onended?.()}}}createGain(){return{gain:{value:1},connect(){},disconnect(){}}}}
  window.AudioContext=AudioMock;
 });
 await page.route('**/api/status',async r=>{const res=await r.fetch();const d=await res.json();await r.fulfill({json:{...d,engine:true,engine_info:{state:'ready',name:'Stockfish teste',path:'test'}}})});
 await page.route('**/api/analyze',async r=>{const d=r.request().postDataJSON();const pv=d.fen.includes(' w ')?['e2e4']:['e7e5'];await r.fulfill({json:{lines:[{type:'cp',score:20,depth:18,pv}]}})});
 await page.route('**/api/analyze/batch',r=>{const d=r.request().postDataJSON();return r.fulfill({json:{results:d.fens.map(fen=>({lines:[{type:'cp',score:10,depth:18,pv:fen.includes(' w ')?['e2e4']:['e7e5'] },{type:'cp',score:0,depth:18,pv:fen.includes(' w ')?['d2d4']:['d7d5']}]}))}})});
 await page.goto(url);await page.locator('body.profile-loading').waitFor({state:'hidden'});
 // Real licensed recordings are selectable and previewable in Appearance only.
 await page.locator('nav [data-nav="settings"]').click();
 await page.locator('[data-tab=settingsAppearance]').click();
 const style=page.locator('#academySoundStyle');
 assert.equal(await style.inputValue(),'classic');
 assert.equal(await page.locator('#settingsAppearance #academySoundStyle').count(),1);
 assert.equal(await page.locator('#page-review #academySoundStyle, #page-train #academySoundStyle').count(),0);
 await page.locator('#sound').selectOption('off');
 const audioBefore=await page.evaluate(()=>window.playedAudio.length);
 await page.locator('#academySoundPreview').click();
 assert.equal(await page.locator('#sound').inputValue(),'off');
 assert.equal(await page.evaluate(()=>window.playedAudio.length),audioBefore+1);
 await style.selectOption('soft');
 assert.equal(await page.evaluate(()=>document.body.dataset.academySoundStyle),'soft');
 await page.locator('#academySoundPreview').click();
 const two=await page.evaluate(()=>window.playedAudio.slice(-2));
 assert.notEqual(two[0].sum,two[1].sum);
 assert(two.every(x=>x.sampleRate===48000&&x.peak>0&&x.peak<=.95));
 await page.locator('#academyCapturePreview').click();
 assert.notEqual(await page.evaluate(()=>window.playedAudio.at(-1).length),two[1].length);
 const recorded=await page.evaluate(()=>{const ctx=new AudioContext();return ['classic','soft'].every(style=>['move','capture','castle','promotion'].every(kind=>{const b=recordedBuffer(kind,style,ctx);return b===recordedBuffer(kind,style,ctx)&&b.sampleRate===48000&&b.getChannelData(0).some(v=>v!==0)}))});
 assert(recorded);
 await page.locator('#sound').selectOption('on');
 await style.selectOption('classic');
 await page.locator('nav [data-nav="review"]').click();
 const coach=page.locator('#reviewCoach');await coach.waitFor({state:'visible'});
 assert.match(await coach.textContent(),/EXPLICADOR CAISSA/);
 assert.match(await coach.textContent(),/Analisar partida\/posição/);
 // Live evaluation updates the explainer even without a completed batch.
 await page.locator('#liveReviewEnabled').check();
 await coach.locator('.review-coach-message').filter({hasText:'e4'}).waitFor({timeout:15000});
 assert.match(await coach.textContent(),/Stockfish/);
 assert.equal(await page.locator('#reviewEval').textContent(),'+0.20');
 await page.locator('#liveReviewEnabled').uncheck();
 // No stale evaluation after switching to another position.
 await page.locator('#reviewPGN').fill('1. e4 e5 2. Nf3 Nc6 *');await page.locator('#reviewRun').click();
 await page.locator('#reviewStatus').filter({hasText:'Análise concluída'}).waitFor({timeout:20000});
 await page.locator('#reviewNext').click();assert.match(await coach.locator('.review-coach-message').textContent(),/As brancas jogaram e4/);assert(!/\bmotor\b/i.test(await coach.textContent()));assert.match(await page.locator('#reviewCurrent .review-explanation').textContent(),/As brancas jogaram e4/);
 assert.match(await coach.locator('[data-coach-section=last]').textContent(),/e4/);
 assert.match(await coach.locator('[data-coach-section=position]').textContent(),/pretas têm a vez/);
 assert.match(await coach.locator('[data-coach-section=position]').textContent(),/Tensões e ameaças/);
 assert.match(await coach.locator('[data-coach-section=best]').textContent(),/e5/);
 // Move ownership, order and action placement are explicit, independent of theme.
 assert.deepEqual(await coach.locator('[data-coach-section]').evaluateAll(xs=>xs.map(x=>x.dataset.coachSection)),['last','best','position']);
 assert.equal(await coach.locator('.coach-last .coach-side').textContent(),'Brancas');
 assert.equal(await coach.locator('.coach-best .coach-side').textContent(),'Pretas');
 assert.equal(await coach.locator('.coach-last .coach-move').textContent(),'1. e4');
 assert.equal(await coach.locator('.coach-best .coach-move').textContent(),'1... e5');
 assert.equal(await coach.locator('.coach-best').getByRole('button',{name:'Explorar a continuação sugerida'}).count(),1);
 for(const width of [1280,800,390]){
  await page.setViewportSize({width,height:800});
  assert(await coach.locator('.coach-section').evaluateAll(xs=>xs.every(x=>x.scrollWidth<=x.clientWidth+1)));
  assert(await coach.locator('.coach-section h4').evaluateAll(xs=>new Set(xs.map(x=>getComputedStyle(x).color)).size===3));
 }
 await page.setViewportSize({width:1280,height:800});

 const candidates=coach.locator('.coach-candidates');await candidates.locator('summary').click();
 assert.match(await candidates.textContent(),/d5/);
 assert.match(await candidates.textContent(),/mesma profundidade/);
 const highlight=coach.locator('[data-coach-section=position] .coach-highlight').first();
 await highlight.click();assert(await page.locator('#reviewBoard .coach-square').count()>0);
 await highlight.click();assert.equal(await page.locator('#reviewBoard .coach-square').count(),0);assert.equal(await highlight.textContent(),'Destacar no tabuleiro');
 await page.locator('#reviewPhaseReport summary').click();
 assert.match(await page.locator('#reviewPhaseReport').textContent(),/Abertura/);

 await coach.locator('.coach-position-details summary').click();assert.match(await coach.locator('.coach-position-details').textContent(),/Estrutura de peões/);
 const audio=await page.evaluate(()=>window.playedAudio);assert(audio.length>0&&audio[0].peak>0);
 // Test a simple and capturing move and the mute toggle as distinct generated signals.
 const result=await page.evaluate(()=>{
  const old=window.playedAudio.length;
  const p=C.parse(START_FEN),step=C.legal(p).find(m=>C.key(m)==='e2e4');pieceSound(p,step);
  const cap=C.parse('4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1'),m=C.legal(cap).find(x=>C.key(x)==='e4d5');pieceSound(cap,m);
  return window.playedAudio.slice(old);
 });
 assert.equal(result.length,2);assert.notEqual(result[0].length,result[1].length);assert(result.every(x=>x.peak>0&&x.peak<=.95));
 const foley=await page.evaluate(()=>{const ctx=new AudioContext();const take=()=>Array.from(woodenBuffer('move','classic',ctx).getChannelData(0));const a=take(),b=take(),energy=x=>x.reduce((s,v)=>s+v*v,0);return {distinct:a.some((v,i)=>v!==b[i]),duration:a.length/ctx.sampleRate,early:energy(a.slice(0,Math.floor(.025*ctx.sampleRate))),tail:energy(a.slice(Math.floor(.05*ctx.sampleRate))),last:a.at(-1)}});assert(foley.distinct&&foley.duration<.1&&foley.early>20*foley.tail&&foley.last===0);
 await page.locator('#page-review .piece-sound-toggle').click();
 const count=await page.evaluate(()=>window.playedAudio.length);await page.locator('#reviewNext').click();assert.equal(await page.evaluate(()=>window.playedAudio.length),count);assert.equal(await coach.locator('.coach-last .coach-side').textContent(),'Pretas');assert.equal(await coach.locator('.coach-best .coach-side').textContent(),'Brancas');
 await page.locator('#page-review .piece-sound-toggle').click();await page.locator('#reviewPrev').click();assert(await page.evaluate(()=>window.playedAudio.length)>count);
 await page.locator('nav [data-nav="train"]').click();
 await page.locator('#analyze').click();await page.locator('#freePositionCoach').waitFor({state:'visible'});
 await page.locator('#analyzeNow').click();await page.locator('#freePositionCoach .review-coach-message').filter({hasText:'e4'}).waitFor({timeout:15000});

 // A completed free analysis on either side of a move gives an actual comparison.
 await waitForCondition(()=>!analysisRunning);
 await page.locator('#board [data-sq="99"]').click();await page.locator('#board [data-sq="67"]').click();
 await page.locator('#analyzeNow').click();
 await page.locator('#freePositionCoach .review-coach-message').filter({hasText:'As brancas jogaram d4'}).waitFor({timeout:15000});
 assert.match(await page.locator('#freePositionCoach .review-coach-message').textContent(),/e4/);
 assert(!/\bmotor\b/i.test(await page.locator('#freePositionCoach').textContent()));
 assert.match(await page.locator('#freePositionCoach [data-coach-section=position]').textContent(),/pretas têm a vez/);assert.match(await page.locator('#freePositionCoach [data-coach-section=best]').textContent(),/e5/);
 await waitForCondition(()=>!analysisRunning);
 // Free positioning: promotion choices are on the destination file, never below the board.
 const whiteFen='4k3/P7/8/8/8/8/8/4K3 w - - 0 1',blackFen='4k3/8/8/8/8/8/p7/4K3 b - - 0 1';
 const trainingPosition=fen=>page.evaluate(f=>{state=C.parse(f);analysisHistory=[state];selection=-1;orientation=1;flipped=false;analysisRunning=false;resetMarks();draw()},fen);
 async function choosePromotion(board,panel,from,to,flipped=false){
  const source=page.locator(board+' [data-sq="'+from+'"]'),dest=page.locator(board+' [data-sq="'+to+'"]');
  await source.click();await dest.click();
  const picker=page.locator(panel);await picker.waitFor({state:'visible'});
  assert.equal(await picker.locator('.promotion-option img').count(),4);
  const [d,b,p]=await Promise.all([dest.boundingBox(),page.locator(board).boundingBox(),picker.boundingBox()]);
  assert(Math.abs(p.x-d.x)<3&&p.y>=b.y-2&&p.y+p.height<=b.y+b.height+2,'promotion must fit destination file and board: '+JSON.stringify({d,b,p}));
  assert(p.y<=d.y+2&&p.y+p.height>=d.y+d.height-2,'promotion overlaps destination square');
 }
 await trainingPosition(whiteFen);await choosePromotion('#board','#promotion',16,0);await page.locator('#promotion').getByRole('button',{name:'Promover para Cavalo'}).click();
 assert.equal(await page.locator('#board [data-sq="0"]').getAttribute('data-p'),'N');
 await trainingPosition(blackFen);await page.locator('#flipBoard').click();await choosePromotion('#board','#promotion',96,112,true);
 await page.keyboard.press('Escape');assert.equal(await page.locator('#promotion .promotion-option').count(),0);assert.equal(await page.locator('#board [data-sq="96"]').getAttribute('data-p'),'p');
 await choosePromotion('#board','#promotion',96,112,true);await page.locator('#promotion').getByRole('button',{name:'Promover para Torre'}).click();
 assert.equal(await page.locator('#board [data-sq="112"]').getAttribute('data-p'),'r');
 // Same experience from the original review position (no existing variation).
 await page.locator('nav [data-nav="review"]').click();
 await page.evaluate(f=>{reviewGame={positions:[C.parse(f)],moves:[],tags:{}};reviewIndex=0;reviewVariation=null;reviewFlipped=false;reviewScores=[];reviewRows=[];renderGameReview()},whiteFen);
 await choosePromotion('#reviewBoard','#reviewPromotion',16,0);
 await page.locator('#reviewPromotion').getByRole('button',{name:'Promover para Bispo'}).click();
 assert.equal(await page.evaluate(()=>reviewLivePos().b[0]),'B');
 // Specific prophylactic comparison, not a generic mobility count.
 await page.evaluate(()=>{const p=C.parse('4k3/8/8/8/3p1N2/8/8/4K3 w - - 0 1');reviewGame={positions:[p],moves:[],tags:{}};reviewIndex=0;reviewVariation=null;reviewFlipped=false;reviewRows=[];reviewScores=[{lines:[{type:'cp',score:70,depth:18,pv:['f4d3']},{type:'cp',score:0,depth:18,pv:['f4h5','d4d3']}]}];renderGameReview()});
 const plan=page.locator('#reviewCoach .coach-strategy');await plan.locator('summary').click();
 assert.match(await plan.textContent(),/Nd3 impede essa resposta específica/);
 assert.match(await plan.textContent(),/Bloquear um peão passado/);
 await plan.locator('.coach-highlight').first().click();
 assert(await page.locator('#reviewBoard [aria-label="d3"].coach-square').count());
 // Multi-move plan can be expanded without mixing up the current recommendation.
 await page.evaluate(()=>{const p=C.parse('4k3/7p/8/8/8/8/8/N3K3 w - - 0 1');reviewGame={positions:[p],moves:[],tags:{}};reviewIndex=0;reviewVariation=null;reviewFlipped=false;reviewRows=[];reviewScores=[{lines:[{type:'cp',score:20,depth:18,pv:['a1b3','h7h6','b3c5','h6h5']}]}];renderGameReview()});
 const longPlan=page.locator('#reviewCoach .coach-plan');await longPlan.locator('summary').click();
 assert.match(await longPlan.textContent(),/Nb3 → Nc5/);await page.evaluate(()=>renderGameReview());assert(await longPlan.evaluate(x=>x.open),'plan remains open on same position refresh');assert.match(await longPlan.textContent(),/2 para 8 casas/);
 assert.equal(await page.locator('#reviewCoach .coach-best .coach-move').textContent(),'1. Nb3');
 await page.setViewportSize({width:390,height:844});assert(await longPlan.evaluate(x=>x.scrollWidth<=x.clientWidth+1));
 await longPlan.locator('.coach-highlight').click();assert(await page.locator('#reviewBoard [aria-label="a1"].coach-square').count());


 // Opening and evaluation are available without a completed game review.
 await page.setViewportSize({width:1280,height:850});
 await page.evaluate(()=>{localStorage.setItem('caissa-review-live','off');previewReviewPGN('1. e4 e5 2. Nf3 Nc6 3. Bb5 *')});
 await page.locator('#reviewOpeningName').filter({hasText:'C60 · Abertura Espanhola'}).waitFor();
 await page.locator('#reviewOpeningGo').click();
 assert.equal(await page.locator('#reviewPly').textContent(),'5 / 5');
 await page.locator('#reviewFirst').click();
 assert.match(await page.locator('#reviewOpeningName').textContent(),/Espanhola/);
 assert.equal(await page.locator('#reviewEvaluation').getAttribute('data-state'),'unknown');
 await page.evaluate(()=>{reviewScores=[{lines:[{type:'cp',score:220,depth:18,pv:['e2e4']}]},{lines:[{type:'cp',score:270,depth:18,pv:['e7e5']}]}];renderGameReview()});
 const height=()=>page.locator('#reviewEvalFill').evaluate(e=>parseFloat(e.style.height));
 assert(await height()>75);
 assert.equal(await page.locator('#reviewEval').textContent(),'+2.20');
 const track=page.locator('.review-eval-track'),board=page.locator('#reviewBoard');
 assert((await track.boundingBox()).height>=(await board.boundingBox()).height-30);
 const fill=page.locator('#reviewEvalFill');
 const whiteColor=await fill.evaluate(e=>getComputedStyle(e).backgroundColor);
 await page.locator('#reviewFlip').click();
 assert(await height()<25);
 assert.notEqual(await fill.evaluate(e=>getComputedStyle(e).backgroundColor),whiteColor);
 assert.equal(await page.locator('#reviewEval').textContent(),'+2.20');
 await page.locator('#reviewNext').click();
 assert.equal(await page.locator('#reviewEval').textContent(),'−2.70'.replace('−','-'));
 assert(await height()>75);
 await page.locator('#reviewNext').click();
 assert.equal(await page.locator('#reviewEvaluation').getAttribute('data-state'),'unknown');
 await page.locator('#reviewToggleEval').click();assert.equal(await page.locator('#reviewEvaluation').isVisible(),false);
 await page.locator('#reviewPrev').click();assert.equal(await page.locator('#reviewEvaluation').isVisible(),false);
 await page.locator('#reviewToggleEval').click();assert.equal(await page.locator('#reviewEvaluation').isVisible(),true);
 await page.locator('#reviewFocusMode').click();assert.equal(await page.locator('#reviewSide').isVisible(),false);
 assert.equal(await board.isVisible(),true);
 await page.locator('#reviewFocusMode').click();assert.equal(await page.locator('#reviewSide').isVisible(),true);
 await page.locator('#reviewCoachFold > summary').click();assert.equal(await coach.isVisible(),false);
 await page.locator('#reviewNext').click();assert.equal(await coach.isVisible(),false);
 await page.locator('#reviewCoachFold > summary').click();assert.equal(await coach.isVisible(),true);
 for(const width of [1280,800,390]){
  await page.setViewportSize({width,height:850});
  const [a,b]=await Promise.all([track.boundingBox(),board.boundingBox()]);
  assert(a.height>=b.height-30&&a.height>100,JSON.stringify({width,a,b}));
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
 }
 await page.evaluate(()=>{reviewGame={positions:[C.parse('7k/6Q1/6K1/8/8/8/8/8 b - - 0 1')],moves:[],tags:{}};reviewIndex=0;reviewScores=[];reviewRows=[];reviewVariation=null;reviewFlipped=false;renderGameReview()});
 assert.equal(await height(),100);
 assert.match(await page.locator('#reviewEval').textContent(),/1–0/);
 assert.equal(await page.locator('#reviewOpeningName').textContent(),'Posição sem histórico de abertura');
 // Batch progress must update the selected position even with live analysis turned off.
 await page.setViewportSize({width:1280,height:850});
 await page.evaluate(()=>{reviewModeSet('position');$('reviewFEN').value='4k3/7p/8/8/8/8/8/R3K3 w - - 0 1';$('reviewDepth').value='10';$('reviewResults').hidden=false;reviewFlipped=false;});
 let batch=null,releaseBatch;
 await page.route('**/api/analyze/batch',async route=>{batch=route.request().postDataJSON();await new Promise(resolve=>releaseBatch=resolve);return route.fulfill({json:{results:batch.fens.map(()=>({lines:[{type:'cp',score:-80,depth:10,pv:['a1a8']}]}))}})});
 await page.route('**/api/analyze/progress?*',route=>route.fulfill({json:batch?{fen:batch.fens[0],lines:[{type:'cp',score:300,depth:9,pv:['a1a8']}]}:{lines:[]}}));
 await page.locator('#reviewRun').click();
 await page.locator('#reviewEvaluation[aria-label*="provisória"]').waitFor();
 assert.equal(await page.locator('#reviewEval').textContent(),'+3.00');
 releaseBatch();
 await page.locator('#reviewStatus').filter({hasText:'Análise concluída'}).waitFor();
 assert.equal(await page.locator('#reviewEval').textContent(),'-0.80');
 assert.equal(await page.locator('#reviewEvaluation').getAttribute('data-state'),'known');
 console.log('Analysis workspace: ECO, flip, unknown/mate, batch/live, focus, collapsible coach, mobile bar geometry passed');
 assert.deepEqual(errors,[]);console.log('Desktop: wooden audio, mute, live and completed-game explainer, free analysis and on-board promotion for both colors passed.');
 }finally{if(browser)await browser.close();proc.kill();fs.rmSync(dir,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1});
