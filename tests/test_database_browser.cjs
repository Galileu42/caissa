const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const {readFile}=require('node:fs/promises');
const base='http://127.0.0.1:18766';
const pgn='[Event "World Chess Championship Test"]\n[Site "Fixture"]\n[Date "2018.11.09"]\n[Round "1"]\n[White "Alice"]\n[Black "Bob"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 1-0';
(async()=>{
 const proc=spawn('python',['server.py','--no-browser','--no-auto-import','--port','18766'],{stdio:'inherit'});let browser;
 try{
  let ready=false;for(let i=0;i<100;i++){try{if((await fetch(base+'/api/status')).ok){ready=true;break}}catch{}await new Promise(r=>setTimeout(r,100))}
  assert(ready,'server did not start');
  const response=await fetch(base+'/api/broadcast/history',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pgn})});
  assert(response.ok,await response.text().catch(()=>'')); 
  browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1366,height:768}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/api/update/check',r=>r.fulfill({json:{configured:false,available:false}}));
  await page.goto(base);
  await page.locator('nav [data-nav=database]').click();
  await page.locator('#db-pane-games').waitFor();
  assert.equal(await page.locator('.db-pane:visible').count(),1);
  assert.equal(await page.locator('#catFrom').isVisible(),false);
  assert.equal(await page.locator('#histStart').isVisible(),false);
  await page.locator('#officialSearch').fill('Ali');await page.locator('#officialFind').click();await page.locator('#dbPlayerResults button').filter({hasText:'Alice'}).click();
  await page.locator('#officialGames button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#officialGames input[type=checkbox]').first().check();assert.match(await page.locator('#dbExportPGN').textContent(),/1/);
  const downloadResult=page.waitForEvent('download');
  await page.getByRole('link',{name:'Baixar PGN de Alice × Bob'}).click();
  const download=await downloadResult;
  assert.match(download.suggestedFilename(),/^caissa-partida-\d+\.pgn$/);
  const downloadedPgn=await readFile(await download.path(),'utf8');
  assert.match(downloadedPgn,/\[White "Alice"\]/);assert.match(downloadedPgn,/1\. e4 e5/);
  await page.locator('#dbCoverage').filter({hasText:'partidas no acervo local'}).waitFor();
  await page.locator('#dbOpponent').fill('Bob');await page.locator('#dbOpponentApply').click();await page.locator('#officialGames button').filter({hasText:'Bob'}).waitFor();
  await page.locator('#dbPlayerOutcome').selectOption('loss');await page.locator('#officialGames').filter({hasText:'Nenhuma partida encontrada'}).waitFor();
  await page.locator('#dbPlayerOutcome').selectOption('win');await page.locator('#officialGames button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#dbYear').fill('1900');await page.locator('#dbApplyEvent').click();await page.locator('#officialGames').filter({hasText:'Nenhuma partida encontrada'}).waitFor();await page.locator('#dbYear').fill('');await page.locator('#dbApplyEvent').click();await page.locator('#officialGames button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#db-pane-games .db-fold summary').filter({hasText:'Filtros avançados'}).click();assert.equal(await page.locator('#catFrom').isVisible(),true);
  await page.locator('#db-pane-games .db-fold summary').filter({hasText:'Filtros avançados'}).click();
  for(const size of [{width:1366,height:768},{width:800,height:1100},{width:390,height:844}]){
   await page.setViewportSize(size);
   for(const tab of ['games','positions','live','storage']){
    await page.locator('[data-db-tab='+tab+']').click();
    assert.equal(await page.locator('#db-pane-'+tab).isVisible(),true);
    assert.equal(await page.locator('.db-pane:visible').count(),1);
    assert.equal(await page.locator('[data-db-tab='+tab+']').getAttribute('aria-pressed'),'true');
    assert.ok(await page.locator('#content').evaluate(e=>e.scrollWidth<=e.clientWidth+2),tab+' content overflows at '+size.width);
   }
  }
  await page.locator('[data-db-tab=positions]').click();
  await page.locator('#dbEditBoard [aria-label=e2]').click();await page.locator('#dbEditBoard [aria-label=e4]').click();assert.match(await page.locator('#dbPosition').inputValue(),/4P3/);await page.locator('#dbEditUndo').click();assert.match(await page.locator('#dbPosition').inputValue(),/PPPPPPPP/);await page.locator('#dbEditBoard [aria-label=e2]').click();await page.locator('#dbEditBoard [aria-label=e4]').click();
  await page.locator('#db-pane-positions summary').filter({hasText:'Torneio, ano e rodada'}).click();
  await page.locator('#dbPositionEvent').fill('world test');
  await page.locator('#dbPositionYear').fill('2017');
  await page.locator('#dbPositionStart').click();
  await page.locator('#dbPositionStatus').filter({hasText:'0 encontradas'}).waitFor();
  await page.locator('#dbPositionYear').fill('2018');
  await page.locator('#dbPositionRound').fill('1');
  await page.locator('#dbPositionStart').click();await page.locator('#dbPositionRows button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#dbPositionRows button').filter({hasText:'Alice'}).click();
  await page.locator('#page-review').waitFor();
  assert.equal(await page.locator('#reviewWhite').textContent(),'Alice');assert.equal(await page.locator('#liveReviewEnabled').isChecked(),true);
  assert.equal(await page.locator('#reviewBoard .square').count(),64);
  await page.getByRole('heading',{name:'Alice × Bob'}).waitFor();
  assert.match(await page.locator('.db-review-heading').textContent(),/Rodada 1/);
  assert.equal(await page.locator('.db-review-heading').getByRole('link',{name:'Baixar PGN'}).isVisible(),true);
  assert.equal(await page.locator('#reviewPGN').isVisible(),false);
  assert.equal(await page.locator('#reviewRun').textContent(),'Analisar partida');
  assert.ok(await page.locator('#reviewRun').evaluate(e=>e.getBoundingClientRect().top<document.querySelector('#reviewBoard').getBoundingClientRect().top));
  assert.equal(await page.locator('#reviewThreads').isVisible(),false);
  await page.getByText('Configurações de análise',{exact:true}).click();
  await page.locator('#reviewDepth').selectOption('10');
  await page.locator('#reviewThreads').selectOption('2');
  await page.locator('#reviewHash').selectOption('128');
  await page.getByText('Configurações de análise',{exact:true}).click();
  await page.locator('#liveReviewEnabled').uncheck();
  await page.route('**/api/analyze/batch',r=>{
   const req=r.request().postDataJSON();
   assert.equal(req.depth,10);assert.equal(req.threads,2);assert.equal(req.hash_mb,128);assert.equal(req.multipv,3);
   return r.fulfill({json:{results:req.fens.map(()=>({lines:[{type:'cp',score:10,depth:10,pv:[]}]}))}});
  });
  assert.equal(await page.locator('#reviewPly').textContent(),'1 / 4');
  await page.locator('#reviewRun').click();
  await page.locator('#reviewStatus').filter({hasText:'4 lances classificados'}).waitFor();
  assert.equal(await page.locator('#reviewPly').textContent(),'1 / 4');
  const reviewSummary=page.getByText('Resumo, precisão e gráfico',{exact:true});
  await reviewSummary.waitFor();
  assert.equal(await page.locator('#reviewGraph').isVisible(),false);
  await reviewSummary.click();
  assert.equal(await page.locator('#reviewGraph').isVisible(),true);
  assert.equal(await page.locator('#catSaveAnalysis').isVisible(),false);
  await page.locator('.db-review-fold summary').filter({hasText:'Biblioteca pessoal'}).click();
  assert.equal(await page.locator('#catSaveAnalysis').isVisible(),true);
  await page.locator('#dbReviewBack').click();await page.locator('#db-pane-positions').waitFor();assert.equal(await page.locator('#dbPositionRows button').filter({hasText:'Alice'}).count(),1);
  let pending=0,paused=false;
  const months=[
   {name:'lichess_db_broadcast_2026-11.pgn.zst',month:'2026-11',installed:true},
   {name:'lichess_db_broadcast_2026-10.pgn.zst',month:'2026-10',installed:false},
   {name:'lichess_db_broadcast_2025-09.pgn.zst',month:'2025-09',installed:false}
  ];
  await page.route('**/api/broadcast/available',r=>r.fulfill({json:{rows:months}}));
  await page.route('**/api/broadcast/status',r=>r.fulfill({json:{
   phase:pending?'running':'idle',mode:'manual',stage:'download',month:'2026-10',
   total:2,archives:0,download_bytes:1024**2,download_total:4*1024**2,
   enabled:false,installed:1,games:1,queue:{pending,paused}
  }}));
  await page.route('**/api/broadcast/manual',r=>{
   const names=r.request().postDataJSON().names;
   assert.deepEqual(names.sort(),[months[1].name,months[2].name].sort());
   pending=2;
   return r.fulfill({json:{accepted:true,queue:{pending,paused}}});
  });
  await page.route('**/api/broadcast/queue',r=>{
   assert.equal(r.request().postDataJSON().action,'pause');
   paused=true;
   return r.fulfill({json:{pending,paused}});
  });
  await page.locator('[data-db-tab=games]').click();
  await page.getByRole('button',{name:'Baixar partidas',exact:true}).click();
  await page.getByRole('button',{name:/Escolher meses do Lichess/}).click();
  await page.locator('#dbMonthRows').getByText('Instalado').waitFor();
  assert.equal(await page.locator('#dbMonthRows input:disabled').count(),1);
  await page.locator('#dbMonthAll').click();
  await page.locator('#dbMonthYear').selectOption('2025');
  await page.locator('#dbMonthAll').click();
  assert.match(await page.locator('#dbMonthImport').textContent(),/2/);
  await page.locator('#dbMonthImport').click();
  await page.locator('#dbMonthlyTransfer').filter({hasText:'Baixando 25% · 1 MiB / 4 MiB'}).waitFor();
  assert.equal(await page.locator('#officialProgress').evaluate(e=>e.value/e.max),0.25);
  await page.locator('#dbQueuePause').click();
  await page.locator('#dbQueueStatus').filter({hasText:'pausada'}).waitFor();
  await page.locator('#dbMonthlyTransfer').filter({hasText:'Interrompendo'}).waitFor();
  assert.ok(await page.locator('#content').evaluate(e=>e.scrollWidth<=e.clientWidth+2));
  await page.getByRole('button',{name:'Análise',exact:true}).click();
  const imports=page.locator('.review-import-options');
  if(!await imports.evaluate(e=>e.open))await imports.locator(':scope > summary').click();
  await page.locator('#reviewFile').setInputFiles({name:'preview.pgn',mimeType:'application/x-chess-pgn',buffer:Buffer.from(pgn.replace('Alice','Carla'))});
  await page.locator('#reviewWhite').filter({hasText:'Carla'}).waitFor();
  assert.equal(await page.locator('#reviewPly').textContent(),'0 / 4');
  assert.deepEqual(errors,[]);
  console.log('Database tabs, responsive layouts, search, exact position, game review and study disclosure OK');
 }finally{if(browser)await browser.close();proc.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
