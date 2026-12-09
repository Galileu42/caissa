from pathlib import Path
import shutil, subprocess, sys, struct, zlib, json, re
root=Path(__file__).resolve().parents[1]
native=root/"native"
meta=json.loads((native/"version.json").read_text())
version=meta["version"]
if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?",version):raise ValueError("Invalid native version")
config=native/"src-tauri/tauri.conf.json";d=json.loads(config.read_text());d["version"]=version
d.setdefault("bundle",{}).setdefault("android",{})["versionCode"]=meta["androidVersionCode"]
config.write_text(json.dumps(d,indent=2))
cargo=native/"src-tauri/Cargo.toml";cargo.write_text(re.sub(r'^version = "[^"]+"',lambda _:f'version = "{version}"',cargo.read_text(),count=1,flags=re.M))
package=native/"package.json";d=json.loads(package.read_text());d["version"]=version;package.write_text(json.dumps(d,indent=2))
out=native/"dist";out.mkdir(exist_ok=True)
mode=sys.argv[1] if len(sys.argv)>1 else "desktop"
if mode=="android":
    subprocess.run([sys.executable,str(root/"scripts/build_tablet.py")],check=True,cwd=root)
    h=(root/"tablet-dist/index.html").read_text(encoding="utf-8").replace("1.9.0 · prévia","2.0.0-alpha.1 · Android").replace("PRÉVIA TABLET","PRÉVIA ANDROID")
    h=h.replace("</body>","<script>"+(native/"android.js").read_text(encoding="utf-8")+"</script></body>")
    (out/"index.html").write_text(h.replace("2.0.0-alpha.1",version),encoding="utf-8")
else:
    for name in ("chess.js","training.js","app.js","style.css"):shutil.copy2(root/name,out/name)
    (out/"bridge.js").write_text((native/"bridge.js").read_text(encoding="utf-8").replace("2.0.0-alpha.1",version),encoding="utf-8")
    app=out/"app.js";app.write_text(app.read_text(encoding="utf-8").replace("A base completa é instalada automaticamente no primeiro início.","Baixe a base completa quando desejar."),encoding="utf-8")
    h=(root/"index.html").read_text(encoding="utf-8").replace("__CAISSA_VERSION__","2.0.0-alpha.1").replace('<link rel="icon" href="/favicon.ico">','').replace('href="/style.css"','href="style.css"').replace('src="/','src="').replace('<script src="chess.js">','<script src="bridge.js"></script><script src="chess.js">')
    (out/"index.html").write_text(h.replace("2.0.0-alpha.1",version),encoding="utf-8")
# Generate icon without downloading assets.
def chunk(t,b):return struct.pack(">I",len(b))+t+b+struct.pack(">I",zlib.crc32(t+b)&0xffffffff)
n=512;raw=bytearray()
poly=[(90,395),(105,350),(165,285),(260,205),(210,220),(140,270),(90,240),(70,190),(105,135),(175,95),(235,75),(270,35),(305,95),(365,125),(410,185),(438,260),(438,395)]
def inside(x,y):
    hit=False
    for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:hit=not hit
    return hit
for y in range(n):
    raw.append(0)
    for x in range(n):
        fg=inside(x,y) or (83<x<447 and 414<y<451)
        if (x-232)**2+(y-143)**2<12**2:fg=False
        raw.extend((178,220,139,255) if fg else (25,39,31,255))
png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",n,n,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
(native/"icon.png").write_bytes(png)
print("Generated native frontend:",mode)
