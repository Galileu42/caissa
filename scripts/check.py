from pathlib import Path
import subprocess, sys
ROOT=Path(__file__).resolve().parents[1]
for cmd in (["node","--check","app.js"],["node","test.js"],["node","test_training.js"],[sys.executable,"test_server.py"],[sys.executable,"test_updates.py"],[sys.executable,"tests/test_http.py"],[sys.executable,"tests/test_auto_import.py"],[sys.executable,"tests/test_launcher.py"],[sys.executable,"tests/test_profile.py"]):
    subprocess.run(cmd,cwd=ROOT,check=True)
