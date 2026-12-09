const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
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
  await page.locator('#officialSearch').fill('Alice');await page.locator('#officialFind').click();
  await page.locator('#officialGames button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#db-pane-games .db-fold summary').click();assert.equal(await page.locator('#catFrom').isVisible(),true);
  await page.locator('#db-pane-games .db-fold summary').click();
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
  await page.locator('#dbPosition').fill('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1');
  await page.locator('#dbPositionStart').click();await page.locator('#dbPositionRows button').filter({hasText:'Alice'}).waitFor();
  await page.locator('#dbPositionRows button').filter({hasText:'Alice'}).click();
  await page.locator('#page-review').waitFor();
  assert.equal(await page.locator('#reviewWhite').textContent(),'Alice');
  assert.equal(await page.locator('#reviewBoard .square').count(),64);
  assert.equal(await page.locator('#catSaveAnalysis').isVisible(),false);
  await page.locator('.db-review-fold summary').filter({hasText:'Biblioteca pessoal'}).click();
  assert.equal(await page.locator('#catSaveAnalysis').isVisible(),true);

  await page.locator('nav [data-nav=academy]').click();
  await page.locator('#academyTabs [data-tab=academyOpenings]').click();
  await page.locator('#openingResults .opening-result-row').first().waitFor();
  assert.equal(await page.locator('#openingBoard .square').count(),64);
  await page.locator('#openingSearch').fill('Siciliana');
  await page.locator('#openingResults .opening-result-row').first().waitFor();
  assert.match(await page.locator('#openingResults .opening-result-row').first().textContent(),/Sicilian|Siciliana/i);
  await page.locator('#openingResults .opening-result-row').first().click();
  await page.locator('#openingNext').click();
  assert.match(await page.locator('#openingProgress').textContent(),/^1 \/ /);
  await page.locator('#openingSearch').fill('Ruy Lopez Spassky');
  await page.locator('#openingResults .opening-result-row').first().click();
  assert.match(await page.locator('#openingProgress').textContent(),/0 \/ 36/);
  await page.locator('#openingSearch').fill('Siciliana');
  await page.locator('#openingResults .opening-result-row').filter({hasText:/B20.*Defesa Siciliana · 1 lances/}).first().click();
  await page.locator('#openingNext').click();await page.locator('#openingNext').click();
  await page.route('**/api/study/masters',r=>r.fulfill({json:{source:'Lichess Masters (fixture)',moves:[{uci:'g1f3',white:70,draws:20,black:10},{uci:'b1c3',white:20,draws:10,black:10}]}}));
  await page.locator('#theoryMasters').click();await page.locator('#theoryRows button').first().waitFor();
  await page.locator('#theoryRows button').first().click();assert.match(await page.locator('#openingProgress').textContent(),/3 \/ 3/);
  await page.route('**/api/analyze',r=>{const d=r.request().postDataJSON();assert.equal(d.depth,28);assert.equal(d.live,true);return r.fulfill({json:{engine:'Stockfish test',lines:[{type:'cp',score:20,depth:28,pv:['d7d6']}]}})});
  await page.locator('#theoryDepth').selectOption('28');await page.locator('#theoryAnalyze').click();await page.locator('#theoryEngineRows button').first().waitFor();assert.match(await page.locator('#theoryEngineRows').textContent(),/Profundidade 28/);
  await page.locator('#openingStudy .opening-editor summary').click();await page.locator('#openingSaveLine').click();
  await page.locator('[data-opening-tab=repertoire]').click();
  assert.equal(await page.locator('#openingBoard').isVisible(),false);
  assert.ok(await page.locator('#academyOpeningList .tools').count()>0);
  await page.locator('[data-opening-tab=catalogue]').click();
  for(const size of [{width:1366,height:768},{width:800,height:1100},{width:390,height:844}]){
    await page.setViewportSize(size);
    assert.ok(await page.locator('#content').evaluate(e=>e.scrollWidth<=e.clientWidth+2),'openings overflow '+size.width);
    const board=await page.locator('#openingBoard').boundingBox();assert.ok(board&&Math.abs(board.width-board.height)<3);
  }
  assert.deepEqual(errors,[]);
  console.log('Database tabs, responsive layouts, search, exact position, game review and study disclosure OK');
 }finally{if(browser)await browser.close();proc.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
