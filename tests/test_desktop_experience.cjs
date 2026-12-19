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
 const page=await browser.newPage({viewport:{width:1280,height:800}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.addInitScript(()=>{
  window.playedAudio=[];
  class AudioMock{constructor(){this.sampleRate=44100;this.state='running';this.destination={}}createBuffer(channels,length){const a=new Float32Array(length);return{getChannelData:()=>a,length}}createBufferSource(){return{connect(){},disconnect(){},start(){const samples=this.buffer.getChannelData(0);window.playedAudio.push({length:samples.length,peak:Math.max(...samples.map(Math.abs)),sum:samples.reduce((a,b)=>a+Math.abs(b),0)});this.onended?.()}}}createGain(){return{gain:{value:1},connect(){},disconnect(){}}}}
  window.AudioContext=AudioMock;
 });
 await page.route('**/api/status',async r=>{const res=await r.fetch();const d=await res.json();await r.fulfill({json:{...d,engine:true,engine_info:{state:'ready',name:'Stockfish teste',path:'test'}}})});
 await page.route('**/api/analyze',async r=>{const d=r.request().postDataJSON();const pv=d.fen.includes(' w ')?['e2e4']:['e7e5'];await r.fulfill({json:{lines:[{type:'cp',score:20,depth:18,pv}]}})});
 await page.route('**/api/analyze/batch',r=>{const d=r.request().postDataJSON();return r.fulfill({json:{results:d.fens.map(fen=>({lines:[{type:'cp',score:10,depth:18,pv:fen.includes(' w ')?['e2e4']:['e7e5'] }]}))}})});
 await page.goto(url);await page.waitForFunction(()=>!document.body.classList.contains('profile-loading'));
 await page.locator('nav [data-nav="review"]').click();
 const coach=page.locator('#reviewCoach');await coach.waitFor({state:'visible'});
 assert.match(await coach.textContent(),/EXPLICADOR CAISSA/);
 assert.match(await coach.textContent(),/Analisar partida\/posição/);
 // Live evaluation updates the explainer even without a completed batch.
 await page.locator('#liveReviewEnabled').check();
 await coach.locator('.review-coach-message').filter({hasText:'e4'}).waitFor({timeout:15000});
 assert.match(await coach.textContent(),/Stockfish/);
 await page.locator('#liveReviewEnabled').uncheck();
 // No stale evaluation after switching to another position.
 await page.locator('#reviewPGN').fill('1. e4 e5 2. Nf3 Nc6 *');await page.locator('#reviewRun').click();
 await page.locator('#reviewStatus').filter({hasText:'Análise concluída'}).waitFor({timeout:20000});
 await page.locator('#reviewNext').click();assert.match(await coach.textContent(),/e4/);
 const audio=await page.evaluate(()=>window.playedAudio);assert(audio.length>0&&audio[0].peak>0);
 // Test a simple and capturing move and the mute toggle as distinct generated signals.
 const result=await page.evaluate(()=>{
  const old=window.playedAudio.length;
  const p=C.parse(START_FEN),step=C.legal(p).find(m=>C.key(m)==='e2e4');pieceSound(p,step);
  const cap=C.parse('4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1'),m=C.legal(cap).find(x=>C.key(x)==='e4d5');pieceSound(cap,m);
  return window.playedAudio.slice(old);
 });
 assert.equal(result.length,2);assert.notEqual(result[0].length,result[1].length);assert(result.every(x=>x.peak>0&&x.peak<=.95));
 await page.locator('#page-review .piece-sound-toggle').click();
 const count=await page.evaluate(()=>window.playedAudio.length);await page.locator('#reviewNext').click();assert.equal(await page.evaluate(()=>window.playedAudio.length),count);
 await page.locator('#page-review .piece-sound-toggle').click();await page.locator('#reviewPrev').click();assert(await page.evaluate(()=>window.playedAudio.length)>count);
 await page.locator('nav [data-nav="train"]').click();
 await page.locator('#analyze').click();await page.locator('#freePositionCoach').waitFor({state:'visible'});
 await page.locator('#analyzeNow').click();await page.locator('#freePositionCoach .review-coach-message').filter({hasText:'e4'}).waitFor({timeout:15000});
 assert.deepEqual(errors,[]);console.log('Desktop: wooden audio, mute, live and completed-game explainer, free analysis passed.');
 }finally{if(browser)await browser.close();proc.kill();fs.rmSync(dir,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1});
