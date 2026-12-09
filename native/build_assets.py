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
    import csv
    with (root/"demo.csv").open(encoding="utf-8",newline="") as f:
        puzzles=[dict(id=x["PuzzleId"],fen=x["FEN"],moves=x["Moves"],rating=int(x["Rating"]),popularity=int(x["Popularity"]),themes=x["Themes"],game=x["GameUrl"],openings=x["OpeningTags"]) for x in csv.DictReader(f)]
    for name in ("chess.js","training.js","app.js","style.css"):shutil.copy2(root/name,out/name)
    shutil.copy2(root/"scripts/tablet_api.js",out/"tablet_api.js")
    for name in ("mobile-api.js","mobile-engine.js","mobile.css","android.js"):shutil.copy2(native/name,out/name)
    (out/"mobile-config.js").write_text("document.documentElement.classList.add('caissa-android');window.CAISSA_MOBILE_VERSION="+json.dumps(version)+";window.CAISSA_PREVIEW_PUZZLES="+json.dumps(puzzles,ensure_ascii=False)+";",encoding="utf-8")
    app=out/"app.js";app.write_text(app.read_text(encoding="utf-8").replace("A base completa é instalada automaticamente no primeiro início.","Baixe a base oficial quando desejar.").replace("Preparando Stockfish automaticamente…","Preparando Stockfish offline…"),encoding="utf-8")
    h=(root/"index.html").read_text(encoding="utf-8").replace("__CAISSA_VERSION__",version).replace('<link rel="icon" href="/favicon.ico">','').replace('href="/style.css"','href="style.css"').replace('src="/','src="')
    h=h.replace('<link rel="stylesheet" href="style.css">','<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="mobile.css"><script src="mobile-config.js"></script>')
    h=h.replace('<script src="chess.js">','<script src="tablet_api.js"></script><script src="mobile-engine.js"></script><script src="mobile-api.js"></script><script src="chess.js">')
    h=h.replace("</body>",'<script src="android.js"></script></body>')
    h=h.replace("No Windows, a base e o perfil são separados da pasta do programa. Atualizações não precisam baixar a base novamente. Para migrar dados antigos, atualize a instalação que já contém a base antes de abrir outra cópia.","Os exercícios ficam no armazenamento privado do aplicativo. Atualizações assinadas com a mesma chave preservam esses dados. Exporte seu progresso antes de desinstalar uma prévia.")
    h=h.replace("A instalação inicial é automática. Reserve ao menos 15 GB livres e mantenha o CAISSA aberto. Após concluir, os problemas funcionam offline.","Download opcional. Reserve pelo menos 15 GB livres, use Wi-Fi e mantenha o aplicativo aberto até concluir. Depois, os exercícios funcionam offline.")
    h=h.replace("O Stockfish 19 oficial é baixado automaticamente no Windows no primeiro início, quando necessário. Depois de instalado, funciona offline. O motor fica na biblioteca permanente do CAISSA.","Stockfish 19 Lite (WebAssembly, uma thread) está incluído e funciona offline. As consultas aos finais Syzygy usam um leitor próprio; o motor Lite não usa as tabelas durante a busca.")
    h=h.replace("Tentar instalar novamente","Reiniciar motor offline")
    (out/"index.html").write_text(h,encoding="utf-8")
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
