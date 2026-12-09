document.addEventListener("DOMContentLoaded",()=>{
 const root=document.getElementById("settingsUpdates");if(!root)return;
 for(const n of root.children)n.hidden=true;
 const h=document.createElement("h2");h.textContent="Atualizações do Android";
 const p=document.createElement("p");p.textContent="Prévia experimental. O progresso fica neste aplicativo. Versões de teste sem chave permanente podem exigir reinstalação; exporte seu progresso antes de atualizar.";
 const b=document.createElement("button");b.className="primary";b.textContent="Ver versões oficiais";b.onclick=()=>window.__TAURI__.core.invoke("native_open_release").catch(e=>alert(String(e)));
 root.append(h,p,b);
});
document.addEventListener("click",e=>{const a=e.target.closest("a[href^='https://']");if(!a)return;e.preventDefault();window.__TAURI__.core.invoke("native_open_https",{url:a.href}).catch(e=>alert(String(e)))},true);
