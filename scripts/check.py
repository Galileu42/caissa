"""Release preflight: syntax, distribution integrity and regression tests."""
from pathlib import Path
import ast
import io
import json
import subprocess
import sys
import tokenize
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import updates

# Check every source file in the application and test directories without
# touching user data, virtual environments or downloaded chess databases.
for directory in (ROOT, ROOT / "scripts", ROOT / "tests"):
    for path in sorted(directory.glob("*.py")):
        with tokenize.open(path) as source:
            ast.parse(source.read(), filename=str(path))
    for pattern in ("*.js", "*.cjs"):
        for path in sorted(directory.glob(pattern)):
            subprocess.run(["node", "--check", str(path)], cwd=ROOT, check=True)

subprocess.run([sys.executable, str(ROOT / 'scripts' / 'bundle_study_tools.py'), '--check'], cwd=ROOT, check=True)

# Validate the exact distribution allowlist used by the release workflow.
updates.ver(updates.version())
missing = sorted(name for name in updates.REQUIRED if not (ROOT / name).is_file())
if missing:
    raise SystemExit("Required package files missing: " + ", ".join(missing))
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in sorted(updates.FILES):
        path = ROOT / name
        if path.is_file():
            archive.write(path, "Caissa/" + name)
if len(buf.getvalue()) > updates.MAX:
    raise SystemExit("Release archive exceeds updater download limit")
with zipfile.ZipFile(buf) as archive:
    entries = archive.infolist()
    names = {entry.filename.removeprefix("Caissa/") for entry in entries}
    if len(names) != len(entries) or not updates.REQUIRED <= names or not names <= updates.FILES:
        raise SystemExit("Invalid release file list")
    if sum(entry.file_size for entry in entries) > updates.MAX:
        raise SystemExit("Release archive exceeds updater extraction limit")
    if archive.testzip() is not None:
        raise SystemExit("Release archive CRC validation failed")
    if json.loads(archive.read("Caissa/version.json"))["version"] != updates.version():
        raise SystemExit("Release version mismatch")
print("Source syntax and distribution preflight passed", flush=True)

for cmd in (
    ["node", "test.js"],
    ["node", "test_training.js"],
    [sys.executable, "test_server.py"],
    [sys.executable, "test_updates.py"],
    [sys.executable, "tests/test_http.py"],
    [sys.executable, "tests/test_auto_import.py"],
    [sys.executable, "tests/test_launcher.py"],
    [sys.executable, "tests/test_profile.py"],
    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_benchmark_real_library.py"],
    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_review_notes.py"],
    [sys.executable, "scripts/benchmark_database.py", "--rows", "10000"],
):
    subprocess.run(cmd, cwd=ROOT, check=True)
