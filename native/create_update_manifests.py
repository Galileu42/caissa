"""Publish metadata only for a signed native artifact; never use the legacy feed."""
from pathlib import Path
import json, sys, urllib.parse
from datetime import datetime, timezone
root=Path(sys.argv[1])
meta=json.loads(Path("native/version.json").read_text())
version=meta["version"]
out=Path("native-manifests");out.mkdir(exist_ok=True)
base="https://github.com/Galileu42/caissa/releases/download/native-v"+version+"/"
def write(name,data): (out/name).write_text(json.dumps(data,indent=2),encoding="utf-8")
for sig in root.rglob("*.exe.sig"):
    exe=sig.with_suffix("")
    if not exe.is_file():continue
    signature=sig.read_text().strip()
    if not signature:raise ValueError("Empty signature")
    write("latest.json",{"version":version,"pub_date":datetime.now(timezone.utc).isoformat(),"notes":"Atualização da prévia nativa","platforms":{"windows-x86_64":{"url":base+urllib.parse.quote(exe.name),"signature":signature}}})
    break
if list(root.rglob("Caissa_Android_ARM64.apk")):
    write("android.json",{"version":version,"versionCode":meta["androidVersionCode"],"url":base+"Caissa_Android_ARM64.apk"})
