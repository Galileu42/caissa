#[cfg(target_os = "windows")]
mod desktop {
    use serde::{Deserialize, Serialize};
    use std::{io::{BufRead, BufReader}, process::{Child, ChildStdin, Command, Stdio}, os::windows::process::CommandExt, sync::Mutex, time::Duration};
    use tauri::{AppHandle, State, Manager};
    use tauri_plugin_updater::UpdaterExt;
    

    #[derive(Deserialize)]
    struct Hello { port: u16, token: String }
    pub struct Backend { client: reqwest::Client, hello: Hello, child: Mutex<(Child, Option<ChildStdin>)> }
    impl Drop for Backend {
        fn drop(&mut self) {
            self.stop();
        }
    }
    impl Backend {
        fn stop(&self) {
            if let Ok(mut guard) = self.child.lock() {
                let (child,stdin)=&mut *guard;
                drop(stdin.take());
                for _ in 0..30 {
                    if matches!(child.try_wait(), Ok(Some(_))) { return; }
                    std::thread::sleep(Duration::from_millis(100));
                }
                let _ = child.kill(); let _ = child.wait();
            }
        }
        pub fn start() -> Result<Self, Box<dyn std::error::Error>> {
            let exe = std::env::current_exe()?.with_file_name("caissa-backend.exe");
            let mut child=Command::new(exe).creation_flags(0x08000000)
                .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?;
            let stdin=child.stdin.take();
            let stdout=child.stdout.take().ok_or("Sem saída do serviço")?;
            let (tx,rx)=std::sync::mpsc::channel();
            std::thread::spawn(move || { let mut line=String::new(); let res=BufReader::new(stdout).read_line(&mut line); let _=tx.send(res.map(|_|line)); });
            let hello=match rx.recv_timeout(Duration::from_secs(60)).ok().and_then(Result::ok).and_then(|s|serde_json::from_str::<Hello>(&s).ok()) {
                Some(h) if h.port!=0 && h.token.len()>=32 => h,
                _=>{drop(stdin);let _=child.kill();let _=child.wait();return Err("Não foi possível iniciar o serviço local do Caissa.".into());}
            };
            let client=reqwest::Client::builder().no_proxy().redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(720)).build()?;
            Ok(Self{client,hello,child:Mutex::new((child,stdin))})
        }
    }
    #[derive(Serialize)]
    pub struct Reply { status: u16, text: String }
    #[tauri::command]
    pub async fn backend_request(state:State<'_,Backend>,path:String,method:String,body:Option<String>)->Result<Reply,String>{
        let endpoint=path.split('?').next().unwrap_or("");
        let get=["/api/status","/api/profile","/api/puzzles","/api/library/games","/api/library/game","/api/diagnostics","/api/profile/backups","/api/profile/backup","/api/chesscom/archives","/api/chesscom/games","/api/analyze/progress","/api/syzygy/status"];
        let post=["/api/profile","/api/import","/api/engine/install","/api/analyze","/api/analyze/batch","/api/analyze/cancel","/api/study/masters","/api/study/tablebase","/api/syzygy/install","/api/syzygy/cancel","/api/library/import","/api/profile/restore-backup"];
        let allowed=match method.as_str(){"GET"=>get.contains(&endpoint),"POST"=>post.contains(&endpoint),_=>false};
        if !allowed||path.len()>32768||path.contains('#')||path.contains('\\')||body.as_ref().is_some_and(|b|b.len()>25*1024*1024){return Err("Solicitação inválida".into())}
        let url=format!("http://127.0.0.1:{}{}",state.hello.port,path);
        let req=if method=="POST"{state.client.post(url).header("Content-Type","application/json").body(body.unwrap_or_default())}else{state.client.get(url)};
        let response=req.header("X-Caissa-Token",&state.hello.token).send().await.map_err(|e|e.to_string())?;
        let status=response.status().as_u16();let text=response.text().await.map_err(|e|e.to_string())?;Ok(Reply{status,text})
    }
    #[tauri::command]
    pub async fn native_check_update(app:AppHandle)->Result<serde_json::Value,String>{
        if option_env!("CAISSA_SIGNED_UPDATER")!=Some("1"){return Ok(serde_json::json!({"enabled":false,"message":"Prévia sem canal assinado. Use a página oficial de versões."}))}
        let update=app.updater().map_err(|e|e.to_string())?.check().await.map_err(|e|e.to_string())?;
        Ok(match update{Some(u)=>serde_json::json!({"enabled":true,"available":true,"version":u.version,"notes":u.body}),None=>serde_json::json!({"enabled":true,"available":false})})
    }
    #[tauri::command]
    pub async fn native_install_update(app:AppHandle)->Result<(),String>{
        if option_env!("CAISSA_SIGNED_UPDATER")!=Some("1"){return Err("Canal assinado ainda não configurado.".into())}
        let handle=app.clone();
        let updater=app.updater_builder().on_before_exit(move || handle.state::<Backend>().stop()).build().map_err(|e|e.to_string())?;
        let update=updater.check().await.map_err(|e|e.to_string())?.ok_or("Não há atualização disponível")?;
        update.download_and_install(|_,_|{},||{}).await.map_err(|e|e.to_string())?;
        Ok(())
    }
    pub fn configure(builder:tauri::Builder<tauri::Wry>)->tauri::Builder<tauri::Wry>{
        builder.plugin(tauri_plugin_updater::Builder::new().build())
            .setup(|app|{app.manage(Backend::start()?);Ok(())})
            .invoke_handler(tauri::generate_handler![backend_request,native_check_update,native_install_update,super::native_open_release,super::native_open_https])
    }
}
#[tauri::command]
fn native_open_release(app:tauri::AppHandle)->Result<(),String>{
    use tauri_plugin_opener::OpenerExt;
    app.opener().open_url("https://github.com/Galileu42/caissa/releases",None::<&str>).map_err(|e|e.to_string())
}
#[tauri::command]
fn native_open_https(app:tauri::AppHandle,url:String)->Result<(),String>{
    use tauri_plugin_opener::OpenerExt;
    if url.len()>4096||!url.starts_with("https://")||url.chars().any(char::is_control){return Err("Link inválido".into())}
    app.opener().open_url(url,None::<&str>).map_err(|e|e.to_string())
}
#[cfg(target_os="android")]
mod mobile;
#[cfg(target_os="android")]
#[tauri::command]
async fn android_check_update()->Result<serde_json::Value,String>{
    if option_env!("CAISSA_ANDROID_SIGNED")!=Some("1"){
        // Preview discovery only; installation remains Android's responsibility.
        let current=env!("CARGO_PKG_VERSION").strip_prefix("2.0.0-alpha.").and_then(|s|s.parse::<u64>().ok()).ok_or("Versão de prévia inválida")?;
        let client=reqwest::Client::builder().timeout(std::time::Duration::from_secs(20)).redirect(reqwest::redirect::Policy::none()).user_agent("Caissa Android update check").build().map_err(|e|e.to_string())?;
        let r=client.get("https://api.github.com/repos/Galileu42/caissa/releases/tags/v1.9.0").header("Accept","application/vnd.github+json").send().await.map_err(|e|e.to_string())?.error_for_status().map_err(|e|e.to_string())?;
        let data:serde_json::Value=r.json().await.map_err(|e|e.to_string())?;
        let assets=data["assets"].as_array().ok_or("Resposta de releases inválida")?;
        let mut latest=current;
        let mut link=String::new();
        for asset in assets {
            let Some(n)=asset["name"].as_str() else {continue};
            let Some(number)=n.strip_prefix("Caissa_Android_ARM64_2.0.0-alpha.").and_then(|x|x.strip_suffix("_preview.apk")).and_then(|x|x.parse::<u64>().ok()) else {continue};
            let expected=format!("https://github.com/Galileu42/caissa/releases/download/v1.9.0/{n}");
            if number>latest&&asset["browser_download_url"].as_str()==Some(expected.as_str()){latest=number;link=expected;}
        }
        return Ok(serde_json::json!({"enabled":true,"available":latest>current,"version":format!("2.0.0-alpha.{latest}"),"url":link,"preview":true}));
    }
    let current=option_env!("CAISSA_ANDROID_VERSION_CODE").unwrap_or("0").parse::<u64>().map_err(|e|e.to_string())?;
    let client=reqwest::Client::builder().timeout(std::time::Duration::from_secs(20)).build().map_err(|e|e.to_string())?;
    let r=client.get("https://github.com/Galileu42/caissa/releases/download/native-preview-channel/android.json").send().await.map_err(|e|e.to_string())?.error_for_status().map_err(|e|e.to_string())?;
    let body=r.text().await.map_err(|e|e.to_string())?;
    let d:serde_json::Value=serde_json::from_str(&body).map_err(|e|e.to_string())?;
    let code=d["versionCode"].as_u64().ok_or("Versão de Android inválida")?;
    let url=d["url"].as_str().ok_or("Link de APK ausente")?;
    if !url.starts_with("https://github.com/Galileu42/caissa/releases/download/native-v")||!url.ends_with("/Caissa_Android_ARM64.apk"){return Err("Canal Android inválido".into())}
    Ok(serde_json::json!({"enabled":true,"available":code>current,"version":d["version"],"url":url}))
}
#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run(){
    let builder=tauri::Builder::default().plugin(tauri_plugin_opener::init());
    #[cfg(target_os="windows")]
    let builder=desktop::configure(builder);
    #[cfg(target_os="android")]
    let builder=builder.invoke_handler(tauri::generate_handler![native_open_release,native_open_https,android_check_update,mobile::mobile_request]);
    #[cfg(not(any(target_os="windows",target_os="android")))]
    let builder=builder.invoke_handler(tauri::generate_handler![native_open_release,native_open_https]);
    builder.run(tauri::generate_context!()).expect("Erro ao iniciar o Caissa");
}
