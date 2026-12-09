from pathlib import Path
import shutil
native=Path(__file__).resolve().parent
package=native/"node_modules/stockfish"
dest=native/"dist/engine";dest.mkdir(parents=True,exist_ok=True)
for name in ("stockfish-19-lite-single.js","stockfish-19-lite-single.wasm","stockfish-19-single.js","stockfish-19-single.wasm"):
    paths=list(package.rglob(name));assert len(paths)==1,(name,paths)
    shutil.copy2(paths[0],dest/name)
license_files=[p for p in package.iterdir() if p.is_file() and (p.name.lower().startswith("copying") or p.name.lower().startswith("license"))]
assert license_files,"Missing Stockfish GPL license"
for p in license_files:shutil.copy2(p,dest/p.name)
(dest/"SOURCE.txt").write_text("Stockfish.js 19.0.1 (GPLv3)\nCorresponding source: https://github.com/nmrugg/stockfish.js/releases/tag/v19.0.1\nnpm stockfish@19.0.1, lite-single and full-single variants.\n")
total=sum(p.stat().st_size for p in dest.iterdir())
config=native/"dist/mobile-config.js"
with config.open("a",encoding="utf-8") as f:f.write(f"window.CAISSA_ENGINE_BYTES={total};")
print("Stockfish mobile assets:",total,"bytes")
