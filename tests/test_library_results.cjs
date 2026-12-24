/* Real SQLite search and browser cards, including unfinished/unknown PGN results. */
const {chromium}=require('playwright');
const {spawn,execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'caissa-results-'));
const files=['server.py','engine.py','updates.py','launcher.py','index.html','app.js','chess.js','training.js','style.css','demo.csv','version.json'];
for(const f of files)fs.copyFileSync(f,path.join(dir,f));
const url='http://127.0.0.1:18769';
let proc,browser;
(async()=>{try{
 execFileSync('python',['-c',`import server
with server.game_library_conn() as c:
 for i,r in enumerate(['1-0','0-1','1/2-1/2','*','','invalid']):
  c.execute("INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)",(format(i,'064x'),'Histórico · PGN','Alice '+str(i),'Bob '+str(i),'Fixture','2024.01.01',r,'[Round "1"]\\n\\n1. e4 e5 *'))
 server.library_search_indexes(c)
 assert any('games_result_date' in str(row[3]) for row in c.execute("EXPLAIN QUERY PLAN SELECT id FROM games WHERE result='1-0' ORDER BY date DESC,id DESC LIMIT 30")), 'result index not used'
`],{cwd:dir});
 proc=spawn('python',['server.py','--no-browser','--no-auto-import','--port','18769'],{cwd:dir,stdio:'ignore'});
 let ready=false;for(let i=0;i<100;i++){try{if((await fetch(url+'/api/status')).ok){ready=true;break}}catch{}await new Promise(r=>setTimeout(r,100))}assert(ready);
 for(const [result,total] of [['',6],['1-0',1],['0-1',1],['1/2-1/2',1],['unknown',3]]){
  const res=await fetch(url+'/api/library/games?'+new URLSearchParams({catalogue:1,result}));assert(res.ok,await res.clone().text());const data=await res.json();assert.equal(data.total,total);
 }
 browser=await chromium.launch({headless:true,...(process.env.CAISSA_CHROMIUM?{executablePath:process.env.CAISSA_CHROMIUM}:{}),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1280,height:800}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 // Playwright 1.51's waitForFunction uses page-side eval, forbidden by our CSP.
 // Poll ordinary evaluate calls without weakening the production security policy.
 const waitForCondition=async(predicate,arg)=>{
  const deadline=Date.now()+15000;
  while(Date.now()<deadline){if(await page.evaluate(predicate,arg))return;await new Promise(resolve=>setTimeout(resolve,100))}
  throw Error('Condition not reached: '+predicate.toString());
 };
 await page.goto(url);await page.locator('body.profile-loading').waitFor({state:'hidden'});await page.locator('nav [data-nav=database]').click();
 const cards=page.locator('#officialGames .db-game-card');await cards.nth(5).waitFor();
 for(const [kind,score,label,n] of [['white','1–0','Brancas venceram',1],['black','0–1','Pretas venceram',1],['draw','½–½','Empate',1],['unknown','—','Sem resultado informado',3]]){
  const badges=cards.locator('[data-result='+kind+']');assert.equal(await badges.count(),n);assert.equal(await badges.first().locator('strong').textContent(),score);assert.equal(await badges.first().locator('small').textContent(),label);
 }
 assert(await page.locator('#catResult').isVisible());assert.equal(await cards.first().locator('.db-game-player').count(),2);
 for(const [result,n] of [['0-1',1],['1/2-1/2',1],['unknown',3],['',6]]){
  const ready=page.waitForResponse(r=>r.url().includes('/api/library/games?')&&new URL(r.url()).searchParams.get('result')===result);
  await page.locator('#catResult').selectOption(result);await ready;
  await waitForCondition(n=>document.querySelectorAll('#officialGames .db-game-card').length===n,n);
 }
 await page.getByRole('button',{name:'Selecionar página',exact:true}).click();assert.match(await page.locator('#dbExportPGN').textContent(),/6/);
 await page.getByRole('button',{name:'Desmarcar página',exact:true}).click();assert.match(await page.locator('#dbExportPGN').textContent(),/0/);
 for(const width of [1280,800,390,320]){
  await page.setViewportSize({width,height:800});
  assert(await cards.evaluateAll(xs=>xs.every(x=>x.scrollWidth<=x.clientWidth+1)),'card overflow at '+width);
 }
 const preview=page.locator('#officialGames .db-game-preview').first();
 await preview.locator('summary').click();await preview.locator('.db-preview-board .square').nth(63).waitFor();
 assert.match(await preview.locator('p').textContent(),/2\/2/);
 await preview.getByRole('button',{name:'Início',exact:true}).click();assert.match(await preview.locator('p').textContent(),/Posição inicial/);
 await preview.getByRole('button',{name:'Próximo',exact:true}).click();assert.match(await preview.locator('p').textContent(),/1\/2/);
 await preview.getByRole('button',{name:'Final',exact:true}).click();assert.match(await preview.locator('p').textContent(),/2\/2/);
 await preview.getByRole('button',{name:'Analisar esta posição',exact:true}).click();await page.locator('#page-review').waitFor();assert.equal(await page.locator('#reviewPly').textContent(),'2 / 2');
 // Notebook: long general text, independent per-position drafts and persistence.
 const positionNote=page.locator('#reviewPositionNote'),general=page.locator('#reviewGameComment');
 await positionNote.waitFor();await waitForCondition(()=>!document.querySelector('#reviewPositionNote').disabled);
 await general.locator('..').locator('summary').click();
 const longComment='Comentário estratégico com acentuação e observações. '.repeat(150);
 await general.fill(longComment);await page.locator('#reviewGameCommentStatus').filter({hasText:'Anotação salva.'}).waitFor();
 await positionNote.fill('Observação depois de e5: tensão central.');
 await page.locator('#reviewPositionNoteStatus').filter({hasText:'Anotação salva.'}).waitFor();
 await page.locator('#reviewPrev').click();await waitForCondition(()=>!document.querySelector('#reviewPositionNote').disabled&&document.querySelector('#reviewPositionNote').value==='');
 await positionNote.fill('Observação depois de e4: desenvolvimento.');
 await page.locator('#reviewPositionNoteStatus').filter({hasText:'Anotação salva.'}).waitFor();
 await page.locator('#reviewNext').click();await waitForCondition(()=>document.querySelector('#reviewPositionNote').value.includes('depois de e5'));
 assert.equal(await general.inputValue(),longComment);
 await page.getByRole('button',{name:'Ver todas as anotações',exact:true}).click();await page.locator('.review-note-list-row').nth(2).waitFor();
 const downloaded=page.waitForEvent('download');await page.getByRole('button',{name:'Exportar anotações (TXT)',exact:true}).click();const exportFile=await downloaded;const content=fs.readFileSync(await exportFile.path(),'utf8');assert(content.includes(longComment)&&content.includes('depois de e4')&&content.includes('depois de e5'));
 await page.locator('#dbReviewBack').click();await page.reload();await page.locator('body.profile-loading').waitFor({state:'hidden'});await page.locator('nav [data-nav=database]').click();
 await page.locator('#dbStudyFilter').selectOption('annotated');await waitForCondition(()=>document.querySelectorAll('#officialGames .db-game-card').length===1);
 await page.locator('#officialGames .db-game-card').click();await page.locator('#reviewNotebook').waitFor();
 await waitForCondition(()=>document.querySelector('#reviewGameComment').value.length>5000);
 assert.equal(await general.inputValue(),longComment);
 const report=await page.evaluate(()=>{
  const p=C.parse('4k3/8/8/8/3p4/8/1N6/4K3 w - - 0 1'),line={type:'cp',score:10,depth:18,pv:['b2d3']},alt={...line,pv:['e1f1']};
  const ui=Training.coachSections(C,p,{line,lines:[line,alt],detailed:true});
  const details=ui.querySelector('.coach-counterplay');return {text:details?.textContent,open:details?.open};
 });assert(report.open);assert.match(report.text,/Conter um peão passado/);assert.match(report.text,/Nd3/);
 assert.deepEqual(errors,[]);
 console.log('Library result filters, cards, selection and desktop/mobile widths OK');
}finally{if(browser)await browser.close();if(proc)proc.kill();fs.rmSync(dir,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
