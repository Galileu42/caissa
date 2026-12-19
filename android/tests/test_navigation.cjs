/* Browser-level Android UI smoke test, no Android device needed. */
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {spawn}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
const folder=fs.mkdtempSync(path.join(os.tmpdir(),'caissa-mobile-'));
for(const file of ['server.py','engine.py','updates.py','launcher.py','index.html','app.js','chess.js','training.js','style.css','demo.csv','version.json']){
  fs.copyFileSync(path.join(ROOT,file),path.join(folder,file));
}
for(const [core,ui] of [['app.js','navigation.js'],['style.css','navigation.css']]){
  fs.appendFileSync(path.join(folder,core),'\n'+fs.readFileSync(path.join(ROOT,'android/ui',ui),'utf8'));
}
const url='http://127.0.0.1:18767';
const proc=spawn('python',['server.py','--no-browser','--no-auto-import','--port','18767'],{cwd:folder,stdio:'ignore'});
let browser;
(async()=>{
  try{
    for(let i=0;i<100;i++){try{if((await fetch(url+'/api/status')).ok)break}catch{}await new Promise(r=>setTimeout(r,100));}
    browser=await chromium.launch({headless:true,...(process.env.CAISSA_CHROMIUM?{executablePath:process.env.CAISSA_CHROMIUM}:{}),args:['--no-sandbox']});
    for(const viewport of [{width:390,height:844},{width:800,height:1280},{width:1280,height:800}]){
      const p=await browser.newPage({viewport,isMobile:true,hasTouch:true});
      const errors=[];p.on('pageerror',e=>errors.push(String(e)));
      await p.goto(url);await p.locator('.android-nav').waitFor({state:'visible'});
      await p.waitForFunction(()=>!document.body.classList.contains('profile-loading'));
      assert.equal(await p.locator('.android-nav button').count(),5);
      assert.equal(await p.locator('.sidebar').isVisible(),false);
      const bounds=await p.locator('.android-nav').boundingBox();assert(bounds.y+bounds.height<=viewport.height+1,JSON.stringify(bounds));
      assert(await p.locator('.android-dashboard').isVisible());
      for(const [key,id] of [['train','train'],['review','review'],['database','database'],['home','home']]){
        await p.locator('[data-android-page="'+key+'"]').click();
        assert(await p.locator('#page-'+id).isVisible(),key);
        assert.equal(await p.locator('[data-android-page="'+key+'"]').getAttribute('aria-current'),'page');
      }
      async function find(text,label){
        await p.locator('[data-android-page="more"]').click();
        await p.locator('.android-search-input').fill(text);
        await p.locator('.android-result').filter({hasText:label}).click();
        assert(!(await p.locator('.android-catalog').isVisible()));
      }
      await find('stockfish','Stockfish');assert(await p.locator('#settingsEngine').isVisible());
      await find('sons das peças','Sons das peças');assert(await p.locator('#academySoundStyle').isVisible());
      await p.locator('#academySoundStyle').selectOption('soft');
      assert.equal(await p.evaluate(()=>document.body.dataset.academySoundStyle),'soft');
      await p.locator('#academySoundStyle').selectOption('classic');

      await find('syzygy offline','Syzygy offline');assert(await p.locator('#syzygyManager').isVisible());
      await find('aberturas e repertorio','Aberturas e repertório');assert(await p.locator('#academyOpenings').isVisible());
      await find('baixar partidas','Baixar partidas');assert(await p.locator('#db-pane-storage').isVisible());
      await find('analisar posicao','Analisar posição');assert(await p.locator('#reviewPositionInput').isVisible());
      await p.locator('[data-android-page="more"]').click();
      assert.equal(await p.evaluate(()=>window.caissaAndroidBack()),true);
      assert(!(await p.locator('.android-catalog').isVisible()));
      assert.deepEqual(errors,[]);
      console.log('Android navigation OK',viewport);
      await p.close();
    }
  }finally{if(browser)await browser.close();proc.kill();fs.rmSync(folder,{recursive:true,force:true});}
})().catch(e=>{console.error(e);process.exitCode=1;});
