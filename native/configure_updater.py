"""Enable signed desktop updates only when both key inputs are configured."""
import json,os
from pathlib import Path
p=Path(__file__).resolve().parent/"src-tauri/tauri.windows.conf.json"
config=json.loads(p.read_text())
key=os.environ.get("CAISSA_UPDATER_PUBLIC_KEY","").strip()
secret=os.environ.get("TAURI_SIGNING_PRIVATE_KEY","").strip()
enabled=bool(key and secret)
if enabled:
    config.setdefault("bundle",{})["createUpdaterArtifacts"]=True
    config["plugins"]={"updater":{"pubkey":key,"endpoints":["https://github.com/Galileu42/caissa/releases/download/native-preview-channel/latest.json"],"windows":{"installMode":"passive"}}}
    p.write_text(json.dumps(config,indent=2))
with open(os.environ["GITHUB_ENV"],"a") as f:f.write("CAISSA_SIGNED_UPDATER="+("1" if enabled else "0")+"\n")
print("Signed updater enabled" if enabled else "No signing credentials; automatic updates disabled")
