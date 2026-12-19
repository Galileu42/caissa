const {chromium}=require('playwright');
const {spawn,execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const {readFile,mkdtemp,rm,copyFile}=require('node:fs/promises');
const {join}=require('node:path');
const {tmpdir}=require('node:os');
const base='http://127.0.0.1:18766';
const pgn='[Event "World Chess Championship Test"]\n[Site "Fixture"]\n[Date "2018.11.09"]\n[Round "1"]\n[White "Alice"]\n[WhiteElo "2410"]\n[ECO "C20"]\n[Opening "Peão do rei; clássica"]\n[Black "Bob"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 1-0';
(async()=>{
 const work=await mkdtemp(join(tmpdir(),'caissa-database-'));
 const files=JSON.parse(execFileSync('python',['-c','import json,updates; print(json.dumps(sorted(updates.REQUIRED)))'],{encoding:'utf8'}));
 for(const file of files)await copyFile(file,join(work,file));
 const proc=spawn('python',['server.py','--no-browser','--no-auto-import','--port','18766'],{cwd:work,stdio:'inherit'});let browser;
 try{
  let ready=false;for(let i=0;i<100;i++){try{if((await fetch(base+'/api/status')).ok){ready=true;break}}catch{}await new Promise(r=>setTimeout(r,100))}
  assert(ready,'server did not start');
  const response=await fetch(base+'/api/broadcast/history',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pgn})});
  assert(response.ok,await response.text().catch(()=>'')); 
  const personal=await fetch(base+'/api/library/import',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({folder:'Geral',games:[{white:'Alice Local',black:'Bob',event:'Treino pessoal',pgn:pgn.replace('Alice','Alice Local')}]})});
  assert.equal(personal.ok,true);
  browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1366,height:768}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/api/update/check',r=>r.fulfill({json:{configured:false,available:false}}));
  await page.route('**/api/broadcast/historic/status',r=>r.fulfill({json:{
   phase:'paused',games:87,complete:false,resumable_records:100,message:'Importação pausada'
  }}));
  await page.goto(base);
  await page.locator('nav [data-nav=database]').click();
  await page.locator('#db-pane-games').waitFor();
  assert.equal(await page.locator('.db-pane:visible').count(),1);
  assert.equal(await page.locator('#catFrom').isVisible(),false);
  assert.equal(await page.locator('#histStart').isVisible(),false);
  await page.locator('#officialGames button').filter({hasText:'Alice'}).first().waitFor();
  assert.doesNotMatch(await page.locator('#officialGames').textContent(),/Alice Local/);
  await page.locator('#dbCoverage summary').click();
  assert.match(await page.locator('#dbCoverage').textContent(),/PGN local · origem não verificada/);
  await page.locator('#dbCoverage summary').click();
  await page.locator('#officialSearch').fill('Ali');await page.locator('#officialFind').click();await page.locator('#dbPlayerResults button').filter({hasText:'Alice'}).first().waitFor();
  assert.doesNotMatch(await page.locator('#dbPlayerResults').textContent(),/Alice Local/);
  await page.locator('#dbPlayerResults button').filter({hasText:'Alice'}).click();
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
  // Index the temporary PGN explicitly. Automatic jobs are disabled in this test.
  execFileSync('python',['-c','import server, chess.pgn; server.catalogue_batch(chess.pgn)'],{cwd:work});
  const exportButton=page.getByRole('button',{name:'Exportar relatório de preparação (CSV)'});
  async function readReport(){
   const ready=page.waitForEvent('download');
   await exportButton.click();
   const file=await ready;
   assert.equal(file.suggestedFilename(),'caissa-preparacao.csv');
   const bytes=await readFile(await file.path());
   assert.equal(bytes.subarray(0,3).toString('hex'),'efbbbf');
   // Use a CSV reader independent of the application, including multiline fields.
   return JSON.parse(execFileSync('python',['-c',
    'import csv,io,json,sys; print(json.dumps(list(csv.reader(io.TextIOWrapper(sys.stdin.buffer,encoding="utf-8-sig",newline=""),delimiter=";",strict=True))))'
   ],{input:bytes,encoding:'utf8'}));
  }
  await page.locator('#catFrom').fill('2017');
  await page.locator('#catColor').selectOption('white');
  await page.locator('#catStats').click();
  await exportButton.waitFor();
  await page.locator('#catFrom').fill('2025'); // The report belongs to the original query.
  const rows=await readReport();
  const field=name=>rows.find(row=>row[0]===name)?.[1];
  assert.equal(field('Jogador'),'Alice');
  assert.match(field('Escopo'),/Acervo local/);
  assert.equal(field('Ano inicial'),'2017');
  assert.equal(field('Cor'),'white');
  assert.deepEqual(rows.filter(row=>row[0]==='white'),[
   ['white','1','1','0','0','0','100'],
   ['white','Peão do rei; clássica','C20','1','1','0','0','100'],
   ['white','Bob','1','1','0','0']
  ]);
  assert.deepEqual(rows.at(-1),['2018','2410','1']);
  await page.locator('#catFrom').fill('');
  await page.locator('#catColor').selectOption('all');
  const attacks=['=1+1','  +22','\t@abc','\n -42','\u0001 \u200b=cmd','\uFEFF＝1','-7'];
  const title='Réti; "São Paulo"\r\n♞ 杭州';
  await page.route('**/api/catalogue/player?*',r=>r.fulfill({json:{
   name:'Alice',scope:'Teste de CSV',aliases:[title],results:{},
   repertoire:[{color:'black',opening:title,eco:'A04',games:1,wins:0,draws:0,losses:0,score:null}],
   opponents:attacks.map(opponent=>({color:'black',opponent,games:1,wins:0,draws:0,losses:1})),
   years:[{year:2020,rating:null,rated:0},{year:2021,rating:-7,rated:1}]
  }}),{times:1});
  await page.locator('#catStats').click();
  await page.locator('#catStatus').filter({hasText:'Teste de CSV'}).waitFor();
  const edge=await readReport();
  assert.deepEqual(edge.find(row=>row[0]==='Nome no PGN'),['Nome no PGN',title]);
  const black=edge.filter(row=>row[0]==='black');
  assert.deepEqual(black[0],['black',title,'A04','1','0','0','0','']);
  assert.deepEqual(black.slice(1).map(row=>row[1]),attacks.map(value=>"'"+value));
  assert.deepEqual(edge.slice(-2),[['2020','','0'],['2021','-7','1']]);
  await page.locator('#catCollections').click();
  await exportButton.waitFor({state:'detached'});
  console.log('Download CSV via Chromium: PGN, filtros, resultados, Elo, Unicode e fórmulas OK');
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
  await page.waitForFunction(()=>document.querySelector('#histStart')?.textContent==='Retomar importação');
  assert.match(await page.locator('#histStatus').textContent(),/após 100 registros/);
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
  assert.match(await page.locator('.db-review-heading').textContent(),/origem não verificada/);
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
  await page.locator('#reviewCoach .review-provisional').filter({hasText:'profundidade 14'}).waitFor();
  const kinds=await page.evaluate(()=>{
   const original=reviewScores,rows=reviewRows;
   try{
    reviewScores=[0,600,100].map(score=>({lines:[{type:'cp',score,depth:18,pv:[]}]}));
    reviewRows=[];rebuildReviewRows();
    return reviewRows.map(x=>x.kind);
   }finally{reviewScores=original;reviewRows=rows}
  });
  assert.deepEqual(kinds,['blunder','miss']);
  const detail=page.getByLabel('Detalhamento do treinador');
  assert.equal(await detail.inputValue(),'auto');
  await detail.selectOption('deep');
  assert.equal(await detail.inputValue(),'deep');
  await detail.selectOption('simple');
  assert.equal(await detail.inputValue(),'simple');
  await detail.selectOption('auto');
  assert.equal(await detail.inputValue(),'auto');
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
  // Resume a real browser upload against an application-owned partial file.
  const lumData=Buffer.from(pgn.replace('Alice','Lumbra Test'));
  const lumArgs={accepted:true,name:'OTB.pgn',size:lumData.length};
  const lumRequest=async(action,body)=>{
   const r=await fetch(base+'/api/broadcast/lumbra/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
   assert.ok(r.ok,await r.clone().text());return r.json();
  };
  const first=await lumRequest('start',lumArgs);
  const half=Math.floor(lumData.length/2);
  const part=await fetch(base+'/api/broadcast/lumbra/chunk?offset=0',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Caissa-Import':first.token},body:lumData.subarray(0,half)});
  assert.equal((await part.json()).offset,half);
  await lumRequest('pause',{});
  await page.locator('nav [data-nav=database]').click();
  await page.locator('[data-db-tab=storage]').click();
  await page.locator('#lumbraResource').evaluate(e=>e.open=true);
  await page.locator('#lumbraAccepted').check();
  const wrong=Buffer.from(lumData);wrong[0]=wrong[0]===65?66:65;
  await page.locator('#lumbraFile').setInputFiles({name:'OTB.pgn',mimeType:'text/plain',buffer:wrong});
  await page.getByRole('button',{name:'Conferir e retomar envio'}).waitFor();
  await page.locator('#lumbraStart').click();
  await page.locator('#lumbraStatus').filter({hasText:'não corresponde ao parcial'}).waitFor();
  let lumStatus=await (await fetch(base+'/api/broadcast/lumbra/status')).json();
  assert.equal(lumStatus.staged.offset,half);
  assert.equal(lumStatus.games,0);
  await page.locator('#lumbraFile').setInputFiles({name:'OTB.pgn',mimeType:'text/plain',buffer:lumData});
  const sent=page.waitForRequest(r=>r.url().includes('/api/broadcast/lumbra/chunk?offset='));
  await page.locator('#lumbraStart').click();
  assert.match((await sent).url(),new RegExp('offset='+half+'$'));
  await page.locator('#lumbraStatus').filter({hasText:'Importação concluída'}).waitFor();
  lumStatus=await (await fetch(base+'/api/broadcast/lumbra/status')).json();
  assert.equal(lumStatus.games,1);assert.equal(lumStatus.staged,undefined);
  console.log('Lumbra: retomada por SHA-256, arquivo incorreto recusado e envio incremental OK');
  assert.deepEqual(errors,[]);
  console.log('Database tabs, responsive layouts, search, exact position, game review and study disclosure OK');
 }finally{
  if(browser)await browser.close();
  if(proc.exitCode===null&&proc.signalCode===null){
   const closed=new Promise(resolve=>proc.once('close',resolve));proc.kill();await closed;
  }
  await rm(work,{recursive:true,force:true});
 }
})().catch(e=>{console.error(e);process.exitCode=1});
