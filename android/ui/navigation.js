/* Android-only navigation. Reuses the existing page, tab and action handlers. */
(() => {
  'use strict';
  const main = document.getElementById('content');
  const shell = document.querySelector('.shell');
  if (!main || !shell || document.querySelector('.android-nav')) return;
  document.body.classList.add('android-app');
  const q = s => document.querySelector(s);
  const node = (tag, text, cls) => {const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e;};
  const makeButton=(text,cls,fn)=>{const b=node('button',text,cls);b.type='button';b.addEventListener('click',fn);return b;};
  const reset=()=>{main.scrollTop=0;};
  const go=(page,selector,anchor)=>{
    navigatePage(page);
    if(selector)q(selector)?.click();
    reset();
    if(anchor){
      const target=q(anchor);
      if(target){
        for(let parent=target.parentElement;parent&&parent!==main;parent=parent.parentElement)
          if(parent.tagName==='DETAILS')parent.open=true;
        requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));
      }
    }
  };
  const actions=[
    ['Treinamento','♞','Treinar tática','Resolver problemas de xadrez','tática puzzle exercícios mate',()=>q('[data-quick="mixed"]').click()],
    ['Treinamento','⚙','Configurar treino','Escolher temas, dificuldade e tempo','rating filtros blitz rush',()=>go('train','#tabFilters')],
    ['Treinamento','↻','Revisar erros','Repetir exercícios que você errou','revisão espaçada repetição',()=>q('[data-quick="errors"]').click()],
    ['Treinamento','◷','Revisão espaçada','Praticar os exercícios pendentes','repetição memória',()=>q('[data-quick="review"]').click()],
    ['Análise','◈','Analisar partida','Importar PGN e avaliar lances','motor revisão partida erros pgn chess.com',()=>go('review','#reviewTabGame','#reviewPGN')],
    ['Análise','♙','Analisar posição','Montar ou carregar FEN no tabuleiro','posição fen motor estoque stockfish',()=>go('review','#reviewTabPosition','#reviewFEN')],
    ['Análise','⑂','Árvore de variantes','Anotar e explorar linhas de uma partida','pgn variantes comentários estudo',()=>go('review','#reviewTabGame','#studyTreeImport')],
    ['Partidas e acervo','♜','Buscar partidas','Filtrar por jogador, torneio, ano e abertura','biblioteca base jogos pesquisa pgn',()=>go('database','[data-db-tab="games"]')],
    ['Partidas e acervo','⌕','Explorar posições','Encontrar partidas por posição e abertura','fen repertório eco estatísticas',()=>go('database','[data-db-tab="positions"]')],
    ['Partidas e acervo','◉','Torneios ao vivo','Acompanhar transmissões','lichess broadcast campeonato',()=>go('database','[data-db-tab="live"]')],
    ['Partidas e acervo','↓','Baixar partidas','Gerenciar acervos históricos e backups','lumbra figshare partidas importar banco download',()=>go('database','[data-db-tab="storage"]')],
    ['Academia','♛','Plano de estudo','Diagnóstico e recomendações pessoais','academia treinador adaptativo estratégia',()=>go('academy','#academyTabs [data-tab="academyOverview"]')],
    ['Academia','♗','Prática guiada','Exercitar cálculo e habilidades','academia prática estratégia',()=>go('academy','#academyTabs [data-tab="academyPractice"]')],
    ['Academia','♙','Aberturas e repertório','Estudar e montar repertórios','eco abertura branca preta',()=>go('academy','#academyTabs [data-tab="academyOpenings"]')],
    ['Academia','♔','Finais e editor','Estudar finais e editar posições','syzygy tabuleiro fen',()=>go('academy','#academyTabs [data-tab="academyEndings"]')],
    ['Progresso e configurações','▥','Meu progresso','Ver rating, acertos e habilidades','estatísticas desempenho histórico',()=>go('progress','[data-tab="progressOverview"]')],
    ['Progresso e configurações','↓','Downloads','Acompanhar transferências e baixar exercícios','importar download banco puzzles offline',()=>go('settings','[data-tab="settingsLibrary"]')],
    ['Progresso e configurações','♞','Stockfish','Ver estado e opções do motor','engine motor inteligência análise',()=>go('settings','[data-tab="settingsEngine"]')],
    ['Progresso e configurações','♚','Syzygy offline','Gerenciar tabelas de finais','tablebase finais baixar',()=>go('settings','[data-tab="settingsLibrary"]','#syzygyManager')],
    ['Progresso e configurações','◐','Aparência','Trocar peças, tabuleiro e tema','cores interface personalização',()=>go('settings','[data-tab="settingsAppearance"]')],
    ['Progresso e configurações','♫','Sons das peças','Escolher madeira seca, encorpada ou retrô','áudio volume som movimento captura',()=>go('settings','[data-tab="settingsAppearance"]','#academySoundStyle')],
    ['Progresso e configurações','▣','Meus dados','Exportar ou restaurar o progresso','backup salvar json perfil',()=>go('progress','[data-tab="progressData"]')],
    ['Progresso e configurações','⚙','Configurações','Gerenciar recursos do aplicativo','preferências ajustes versão',()=>go('settings')],
  ];
  const dialog=node('dialog','','android-catalog');
  dialog.setAttribute('aria-labelledby','android-catalog-title');
  const header=node('div','','android-catalog-head');
  const h=node('h2','Encontrar uma função');h.id='android-catalog-title';
  const close=makeButton('Fechar','android-close',()=>dialog.close());header.append(h,close);
  const input=node('input','','android-search-input');input.type='search';input.placeholder='Ex.: Stockfish, repertório, PGN';input.setAttribute('aria-label','Buscar função');input.autocomplete='off';
  const results=node('div','','android-catalog-results');results.setAttribute('aria-live','polite');
  dialog.append(header,input,results);document.body.append(dialog);
  let origin=null;
  const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  function renderList(){
    results.replaceChildren();
    const terms=normalize(input.value).trim().split(/\s+/).filter(Boolean);
    let group='';
    for(const action of actions){
      const [category,icon,label,desc,tags,fn]=action;
      if(!terms.every(t=>normalize([category,label,desc,tags].join(' ')).includes(t)))continue;
      if(group!==category){group=category;results.append(node('h3',group));}
      const b=makeButton('','android-result',()=>{dialog.close();fn();});
      const glyph=node('span',icon,'android-glyph');glyph.setAttribute('aria-hidden','true');
      const words=node('span','','android-result-words');words.append(node('strong',label),node('small',desc));
      b.append(glyph,words,node('span','›','android-chevron'));results.append(b);
    }
    if(!results.childElementCount)results.append(node('p','Nenhuma função encontrada. Tente outro termo, como análise ou partidas.','android-no-results'));
    results.scrollTop=0;
  }
  function openCatalog(focusSearch){
    origin=document.activeElement;input.value='';renderList();dialog.showModal();
    if(focusSearch)input.focus();else close.focus({preventScroll:true});
  }
  input.addEventListener('input',renderList);
  dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
  dialog.addEventListener('close',()=>{if(origin&&origin.isConnected)origin.focus({preventScroll:true});});
  window.caissaAndroidBack=()=>{if(dialog.open){dialog.close();return true;}return false;};

  const nav=node('nav','','android-nav');nav.setAttribute('aria-label','Navegação Android');
  const destinations=[['home','⌂','Início'],['train','♞','Treino'],['review','◈','Análise'],['database','♜','Partidas'],['more','⋯','Mais']];
  for(const [page,glyph,label] of destinations){
    const b=makeButton('','android-nav-item',()=>page==='more'?openCatalog(false):go(page));
    b.dataset.androidPage=page;
    const i=node('span',glyph,'android-nav-icon');i.setAttribute('aria-hidden','true');b.append(i,node('span',label));nav.append(b);
  }
  shell.append(nav);
  const search=makeButton('⌕ Buscar','android-open-search',()=>openCatalog(true));search.setAttribute('aria-label','Buscar uma função');q('.topbar').append(search);
  const dashboard=node('section','','android-dashboard');
  dashboard.append(node('h1','O que você quer fazer?'));
  const shortcuts=node('div','','android-shortcuts');
  for(const index of [0,4,7,13,15,16]){
    const [,glyph,label,desc,,fn]=actions[index];
    const b=makeButton('','android-shortcut',index===4?()=>go('review','#reviewTabGame'):fn);
    const i=node('span',glyph,'android-glyph');i.setAttribute('aria-hidden','true');
    const words=node('span');words.append(node('strong',label),node('small',desc));b.append(i,words);shortcuts.append(b);
  }
  dashboard.append(shortcuts,makeButton('Ver todas as funções →','android-all-functions',()=>openCatalog(false)));
  q('#page-home').prepend(dashboard);
  function sync(){
    const active=(location.hash.slice(1)||'home');
    for(const b of nav.children){
      const current=b.dataset.androidPage===active||(b.dataset.androidPage==='more'&&!destinations.slice(0,4).some(d=>d[0]===active));
      if(current)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
    }
  }
  const original=showPage;
  showPage=function(name){original(name);reset();sync();};
  window.addEventListener('hashchange',sync);
  sync();
})();
