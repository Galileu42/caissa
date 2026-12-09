/* Requests go through native IPC; the private loopback port and token are never exposed to JS. */
(()=>{
 document.addEventListener("click",e=>{const a=e.target.closest("a[href^='https://']");if(!a)return;e.preventDefault();window.__TAURI__.core.invoke("native_open_https",{url:a.href}).catch(e=>alert(String(e)))},true);
 const invoke=(...args)=>window.__TAURI__.core.invoke(...args), original=window.fetch.bind(window);
 const res=(d,status=200)=>new Response(JSON.stringify(d),{status,headers:{"Content-Type":"application/json"}});
 window.fetch=async(input,opts={})=>{
   const path=typeof input==="string"?input:input.url;
   if(!path.startsWith("/api/"))return original(input,opts);
   if(path.startsWith("/api/update/"))return res({configured:false,available:false,pending:false,current:"2.0.0-alpha.1"});
   try{const r=await invoke("backend_request",{path,method:opts.method||"GET",body:typeof opts.body==="string"?opts.body:null});return new Response(r.text,{status:r.status,headers:{"Content-Type":"application/json"}})}
   catch(e){return res({error:String(e)},503)}
 };
 document.addEventListener("DOMContentLoaded",()=>{
   const target=document.getElementById("settingsUpdates");
   if(!target)return;
   // Preserve all existing DOM ids for legacy callbacks; use a dedicated native update panel.
   for(const n of target.children)n.hidden=true;
   const section=document.createElement("div");section.className="native-updates";
   const heading=document.createElement("h2");heading.textContent="Atualizações do Caissa";
   const p=document.createElement("p");p.textContent="2.0.0-alpha.1 · Prévia nativa. A instalação preserva a biblioteca desta edição.";
   const status=document.createElement("p");status.setAttribute("role","status");status.className="muted";
   const check=document.createElement("button");check.className="primary";check.textContent="Buscar atualização";
   const install=document.createElement("button");install.textContent="Instalar e reiniciar";install.hidden=true;
   const releases=document.createElement("button");releases.textContent="Abrir versões oficiais";
   check.onclick=async()=>{check.disabled=true;install.hidden=true;status.textContent="Verificando versões…";try{const d=await invoke("native_check_update");status.textContent=!d.enabled?d.message:d.available?"Nova versão: "+d.version:"Você está atualizado.";install.hidden=!d.available}catch(e){status.textContent=String(e)}finally{check.disabled=false}};
   install.onclick=async()=>{if(!confirm("Instalar a atualização assinada e reiniciar o Caissa?"))return;install.disabled=true;status.textContent="Salvando seu progresso…";try{if(reviewBusy||busy||rush?.active||analysisRunning||enginePracticeSide){throw Error("Encerre o treino ou a análise antes de atualizar.")}await flushProfile();if(profileBusy||profilePending||profileConflict)throw Error("Há gravações pendentes. Salve ou exporte o progresso antes de atualizar.");status.textContent="Baixando e verificando assinatura…";await invoke("native_install_update")}catch(e){status.textContent=String(e);install.disabled=false}};
   releases.onclick=()=>invoke("native_open_release").catch(e=>status.textContent=String(e));
   section.append(heading,p,check,install,releases,status);target.append(section);
   const intro=document.createElement("p");intro.className="ux-guide";intro.textContent="Prévia nativa: perfil e banco independentes da versão 1.9.0. Os dados antigos não são apagados nem sobrescritos.";document.getElementById("page-home").prepend(intro);
   document.querySelectorAll("#page-settings p").forEach(n=>{if(n.textContent.includes("A instalação inicial é automática"))n.textContent="Baixe a base completa quando desejar. Reserve pelo menos 15 GB livres."});
 });
})();
