// Real WASM UCI smoke test in Chromium and responsive UI (native data mocked only).
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'),assert=require('assert/strict');
const root=path.join(__dirname,'dist');
const server=http.createServer((req,res)=>{const p=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname.replace(/\/$/,'/index.html'));if(!p.startsWith(root+path.sep)||!fs.existsSync(p)){res.writeHead(404);return res.end()}res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.css':'text/css','.wasm':'application/wasm'})[path.extname(p)]||'application/octet-stream');fs.createReadStream(p).pipe(res)});
(async()=>{let browser;try{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:800,height:1100},isMobile:true,hasTouch:true});
 await page.addInitScript(()=>{window.__TAURI__={core:{invoke:async(cmd,args)=>{if(cmd!=='mobile_request')return {};if(args.path==='/api/status')return{demo:true,storage:{puzzles:0,free:20*1073741824},job:{phase:'idle',message:'Pronto'}};if(args.path==='/api/syzygy/status')return{phase:'idle',installed_files:0,installed_bytes:0,complete_pieces:0,free:20*1073741824,directory:'test',message:'Pronto'};throw Error('Native mock: '+args.path)}}}});
 await page.goto(base);await page.waitForFunction(()=>window.CaissaMobileEngine?.ready,null,{timeout:60000});
 const r=await page.evaluate(async()=>await (await fetch('/api/analyze',{method:'POST',body:JSON.stringify({fen:'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',depth:8,multipv:1})})).json());
 assert.match(r.bestmove,/^[a-h][1-8][a-h][1-8][qrbn]?$/);assert.ok(r.lines.length&&r.lines[0].depth>=8);assert.equal(r.engine,'Stockfish 19 Lite');
 for(const [width,height] of [[800,1100],[1200,800],[390,844]]){await page.setViewportSize({width,height});await page.locator('.sidebar [data-nav=settings]').click();await page.waitForTimeout(150);const x=await page.evaluate(()=>({top:document.querySelector('.sidebar').getBoundingClientRect().top,width:document.documentElement.scrollWidth,viewport:innerWidth,count:document.querySelectorAll('.sidebar nav button').length}));assert.ok(x.top>=24,JSON.stringify(x));assert.ok(x.width<=x.viewport+2,JSON.stringify(x));assert.equal(x.count,6);}
 for(const [width,height] of [[800,1100],[1200,800],[390,844],[320,720]]) {
  await page.setViewportSize({width,height});await page.locator('.sidebar [data-nav=home]').click();
  const snapshot=()=>page.evaluate(()=>{const n=document.querySelector('.sidebar').getBoundingClientRect(),m=document.querySelector('#content'),b=m.getBoundingClientRect();return {nav:[n.left,n.top,n.width,n.height],main:[b.left,b.top,b.width,b.height],scroll:m.scrollTop,root:window.scrollY,doc:document.documentElement.scrollHeight,screen:innerHeight}});
  const first=await snapshot();
  assert.ok(first.nav[1]>=24,JSON.stringify(first));
  assert.ok(first.nav[0]+first.nav[2]<=first.main[0]+1||first.nav[1]+first.nav[3]<=first.main[1]+1,JSON.stringify(first));
  assert.ok(first.main[1]+first.main[3]<=first.screen-24,JSON.stringify(first));
  await page.locator('#content').evaluate(e=>e.scrollTop=e.scrollHeight);
  const after=await snapshot();assert.ok(after.scroll>0,JSON.stringify(after));assert.deepEqual(after.nav,first.nav);assert.equal(after.root,0);assert.ok(after.doc<=after.screen+1);
  await page.locator('.sidebar [data-nav=settings]').click();assert.equal((await snapshot()).scroll,0);
  await page.locator('.sidebar [data-nav=home]').click();assert.equal((await snapshot()).scroll,0);
 }
 await page.setViewportSize({width:800,height:1100});await page.locator('.sidebar [data-nav=review]').click();
 await page.locator('#reviewPGN').fill('1.e4 e5 *');await page.locator('#reviewDepth').selectOption('10');await page.locator('#reviewRun').click();
 await page.locator('#reviewStatus').filter({hasText:'Análise concluída'}).waitFor({timeout:120000});
 await page.locator('#reviewNext').click();assert.match(await page.locator('#reviewCoach .review-coach-title strong').textContent(),/e4/);
 assert.ok((await page.locator('#reviewCoach .review-coach-message').textContent()).length>15);
 await page.locator('#reviewFirst').click();await page.locator('#reviewCoach button').filter({hasText:'Ver ideia do motor'}).click();await page.locator('#reviewVariationTools').waitFor();await page.locator('#reviewCoach button').filter({hasText:'Voltar à partida'}).click();
 assert.equal(await page.locator('#reviewVariationTools').isVisible(),false);

 await page.locator('.sidebar [data-nav=train]').click();
 await page.evaluate(()=>{startSession([{id:'tactical-review-smoke',fen:'6k1/8/5KQ1/8/8/8/8/8 b - - 0 1',moves:'g8h8 g6g7',rating:1200,popularity:100,themes:'mateIn1'}],'review')});
 await page.locator('#solve').click();await page.locator('#tacticalClassify').click();
 await page.locator('#reviewStatus').filter({hasText:'Análise concluída'}).waitFor({timeout:120000});
 assert.ok(await page.locator('#reviewMoves .review-badge').count()>0);assert.equal(await page.locator('#liveReviewEnabled').isChecked(),true);
 await page.locator('#tacticalReviewReturn').click();assert.ok(await page.locator('#reviewLine .review-step .review-badge').count()>0);

 await page.locator('.sidebar [data-nav=academy]').click();
 await page.locator('#academyTabs [data-tab=academyOverview]').click();
 assert.equal(await page.locator('#academySkills .dash-skill').count(),6);
 assert.equal(await page.locator('#labCalendar .lab-day').count(),35);
 await page.locator('#labCalendar .lab-day').first().click();assert.match(await page.locator('#labDayDetail').textContent(),/min/);
 await page.locator('#labGoal').selectOption('60');assert.match(await page.locator('#labGoalStatus').textContent(),/60 min/);
 await page.setViewportSize({width:320,height:720});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));

 await page.locator('#academyTabs [data-tab=academyOpenings]').click();await page.locator('#openingSearch').fill('Siciliana Najdorf');await page.locator('#openingResults button').first().click();await page.locator('#openingPractice').click();await page.locator('#openingAnswer').fill('e4');await page.locator('#openingCheck').click();assert.match(await page.locator('#openingFeedback').textContent(),/Correto/);await page.locator('#openingStudyMode').click();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));

 await page.setViewportSize({width:390,height:844});await page.locator('nav [data-nav=train]').click();
 await page.evaluate(()=>{if(analysisMode)$('analysisExit').click();done=true;busy=false;startSession([0,1].map(i=>({id:'mobile-nav-'+i,fen:'6k1/8/5KQ1/8/8/8/8/8 b - - 0 1',moves:'g8h8 g6g7',rating:1200,popularity:100,themes:'mateIn1'})),'normal')});
 await page.locator('#puzzleAutoNext').check();await page.locator('#board [aria-label^="g6 "]').click();await page.locator('#board [aria-label^="g7"]').click();
 await page.locator('#sessionLabel').filter({hasText:'2 / 2'}).waitFor({timeout:10000});
 const oldRating=await page.evaluate(()=>stats.rating);await page.locator('#previousPuzzle').click();assert.match(await page.locator('#sessionLabel').textContent(),/1 \/ 2/);
 await page.locator('#puzzleAutoNext').uncheck();await page.locator('#puzzleEvalToggle').uncheck();assert.equal(await page.locator('#evaluation').isVisible(),false);
 await page.locator('#next').click();assert.equal(await page.evaluate(()=>stats.rating),oldRating);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
 console.log('Real Stockfish WASM, safe areas, navigation and coach review passed');
 }finally{if(browser)await browser.close();server.close()}})().catch(e=>{console.error(e);process.exitCode=1});
