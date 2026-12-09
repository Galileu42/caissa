// Real WASM UCI smoke test in Chromium and responsive UI (native data mocked only).
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'),assert=require('assert/strict');
const root=path.join(__dirname,'dist');
const server=http.createServer((req,res)=>{const p=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname.replace(/\/$/,'/index.html'));if(!p.startsWith(root+path.sep)||!fs.existsSync(p)){res.writeHead(404);return res.end()}res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.css':'text/css','.wasm':'application/wasm'})[path.extname(p)]||'application/octet-stream');fs.createReadStream(p).pipe(res)});
(async()=>{let browser;try{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:800,height:1100},isMobile:true,hasTouch:true});
 await page.addInitScript(()=>{let profile={revision:0,state:null};const cache=new Map();window.__TAURI__={core:{invoke:async(cmd,args)=>{if(cmd!=='mobile_request')return {};if(args.path==='/api/mobile/migrate')return{migrated:true};
 if(args.path==='/api/profile'){if(!args.body)return profile;if(args.body.revision!==profile.revision)return{conflict:true,revision:profile.revision};profile={revision:profile.revision+1,state:args.body.state};return{revision:profile.revision,saved:true}}
 if(args.path==='/api/mobile/cache/get')return cache.get(args.body.key)||null;
 if(args.path==='/api/mobile/cache/put'){cache.set(args.body.key,args.body.value);return{ok:true}}
 if(args.path.startsWith('/api/chesscom/archives?'))return{username:'tester',months:['2026/12']};
 if(args.path.startsWith('/api/chesscom/games?'))return{username:'tester',month:'2026/12',games:[{white:{username:'tester',rating:1000,result:'win'},black:{username:'other',rating:1000,result:'resigned'},time_class:'rapid',end_time:1796810400,pgn:'1.e4 e5 *'}]};
 if(args.path==='/api/status')return{demo:true,storage:{puzzles:0,free:20*1073741824},job:{phase:'idle',message:'Pronto'}};if(args.path==='/api/syzygy/status')return{phase:'idle',installed_files:0,installed_bytes:0,complete_pieces:0,free:20*1073741824,directory:'test',message:'Pronto'};throw Error('Native mock: '+args.path)}}}});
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
 await page.waitForFunction(()=>!reviewLiveActive);
 await page.locator('#chesscomUser').fill('tester');await page.locator('#chesscomLoad').click();await page.locator('#chesscomGames .chesscom-game').waitFor();
 const full=await page.evaluate(async()=>{await window.CaissaMobileEngine.select('full');return window.CaissaMobileEngine.search({fen:'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',depth:8,multipv:1})});
 assert.equal(full.engine,'Stockfish 19 completo');assert.match(full.bestmove,/^[a-h][1-8][a-h][1-8][qrbn]?$/);assert.ok(full.lines[0].depth>=8);
 await page.evaluate(()=>window.CaissaMobileEngine.select('lite'));
 console.log('Full and Lite Stockfish, native API bridge and public game import UI passed');
 console.log('Real Stockfish WASM, safe areas, navigation and coach review passed');
 }finally{if(browser)await browser.close();server.close()}})().catch(e=>{console.error(e);process.exitCode=1});
