document.addEventListener("DOMContentLoaded",()=>{
 const root=document.getElementById("settingsUpdates");if(!root)return;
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
