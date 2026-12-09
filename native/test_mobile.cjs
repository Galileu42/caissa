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
 console.log('Real Stockfish WASM and Android navigation smoke passed');
 }finally{if(browser)await browser.close();server.close()}})().catch(e=>{console.error(e);process.exitCode=1});
