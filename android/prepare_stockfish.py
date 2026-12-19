"""Fetch pinned official binary, verify its digest, include GPL notice."""
import hashlib
import pathlib
import shutil
import tarfile
import tempfile
import urllib.request

TAG = "sf_19"
ASSET = "stockfish-android-arm64-universal.tar.gz"
BASE = "https://github.com/official-stockfish/Stockfish/releases/download/" + TAG
SHA256 = "ebb24051aa4a222b4daaf049b882ecf1163d370c128fe02316602643f4d5e426"
ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "app/src/main"
native = SRC / "jniLibs/arm64-v8a/libstockfish.so"
notices = SRC / "assets/stockfish"
native.parent.mkdir(parents=True, exist_ok=True)
notices.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    archive = pathlib.Path(tmp) / ASSET
    urllib.request.urlretrieve(BASE + "/" + ASSET, archive)
    if hashlib.file_digest(archive.open("rb"), "sha256").hexdigest() != SHA256:
        raise RuntimeError("Stockfish SHA-256 mismatch")
    with tarfile.open(archive) as packed:
        files = [m for m in packed.getmembers() if m.isfile()]
        candidates = [m for m in files if pathlib.PurePosixPath(m.name).name in ("stockfish-android-arm64-universal", "stockfish")]
        if len(candidates) != 1:
            raise RuntimeError("Unexpected archive members: " + str([m.name for m in files]))
        with packed.extractfile(candidates[0]) as src, native.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        for member in files:
            name = pathlib.PurePosixPath(member.name).name
            if name.lower() in ("copying.txt", "license", "license.txt", "authors", "authors.txt", "readme.md"):
                (notices / name).write_bytes(packed.extractfile(member).read())
    if native.read_bytes()[:4] != b"\x7fELF":
        raise RuntimeError("Expected Android ELF executable")
    native.chmod(0o755)
    if not any(p.name.lower() in ("copying.txt", "license", "license.txt") for p in notices.iterdir()):
        raise RuntimeError("Stockfish license missing from archive")
    (notices / "SOURCE.txt").write_text(
        "Stockfish 19, GPLv3. Unmodified official executable. Corresponding source and build instructions:\n"
        "https://github.com/official-stockfish/Stockfish/tree/sf_19\n"
        "https://github.com/official-stockfish/Stockfish/archive/refs/tags/sf_19.tar.gz\n"
        "Pinned binary: " + BASE + "/" + ASSET + "\nSHA-256: " + SHA256 + "\n")
