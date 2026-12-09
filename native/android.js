document.addEventListener("DOMContentLoaded",()=>{
 const root=document.getElementById("settingsUpdates");if(!root)return;
 const notice=document.createElement("p");notice.className="mobile-notice";notice.textContent="Android · Stockfish offline, exercícios e finais sob demanda. Seu progresso fica neste dispositivo.";document.querySelector(".topbar").after(notice);
 const settings=document.getElementById("settingsLibrary");if(settings){const p=settings.querySelector(".storage-location p:last-child");if(p)p.textContent="Biblioteca privada no Android. Não desinstale sem exportar seu progresso.";}
 const engineText=document.querySelector("#settingsEngine p:last-of-type");if(engineText){const a=document.createElement("p");a.className="muted";const link=document.createElement("a");link.href="https://github.com/nmrugg/stockfish.js/releases/tag/v19.0.1";link.textContent="Código-fonte Stockfish.js (GPLv3)";a.append("Motor offline: ",link);engineText.after(a);}
 const engineThreads=document.querySelectorAll('select[id*="Threads"],select[id*="threads"]');for(const t of engineThreads){for(const option of t.options)if(Number(option.value)>1)option.disabled=true;const one=[...t.options].find(o=>Number(o.value)===1);if(one)t.value=one.value;t.title="Motor móvel de uma thread";}
 const checkLater=document.getElementById("chesscomLoad");if(checkLater){checkLater.title="Importação online ainda não disponível nesta edição; use PGN manual.";}
 const syz=document.getElementById("syzygyManager");if(syz){const note=document.createElement("p");note.className="muted";note.textContent="Consultas exatas offline no editor de finais. O Stockfish Lite não carrega as tabelas durante a análise.";syz.prepend(note);const sel=document.getElementById("tbPieces");if(sel)sel.value="3";}
 
 for(const n of root.children)n.hidden=true;
 const h=document.createElement("h2");h.textContent="Atualizações do Android";
 const p=document.createElement("p");p.textContent="Prévia experimental. O progresso fica neste aplicativo. Versões de teste sem chave permanente podem exigir reinstalação; exporte seu progresso antes de atualizar.";
 const b=document.createElement("button");b.className="primary";b.textContent="Ver versões oficiais";b.onclick=()=>window.__TAURI__.core.invoke("native_open_release").catch(e=>alert(String(e)));
 const status=document.createElement("p");status.setAttribute("role","status");status.className="muted";
 const check=document.createElement("button");check.textContent="Buscar atualização";check.className="primary";
 const install=document.createElement("button");install.textContent="Baixar APK da atualização";install.hidden=true;let url="";
 check.onclick=async()=>{check.disabled=true;install.hidden=true;status.textContent="Verificando…";try{const d=await window.__TAURI__.core.invoke("android_check_update");status.textContent=!d.enabled?d.message:d.available?"Nova versão: "+d.version:"Você está atualizado.";if(d.available){url=d.url;install.hidden=false}}catch(e){status.textContent=String(e)}finally{check.disabled=false}};
 install.onclick=()=>{if(confirm("Baixar APK oficial? O Android pedirá confirmação para atualizar."))window.__TAURI__.core.invoke("native_open_https",{url}).catch(e=>status.textContent=String(e))};
 b.classList.remove("primary");
 root.append(h,p,check,install,b,status);
});
document.addEventListener("click",e=>{const a=e.target.closest("a[href^='https://']");if(!a)return;e.preventDefault();window.__TAURI__.core.invoke("native_open_https",{url:a.href}).catch(e=>alert(String(e)))},true);
