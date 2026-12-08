"""Publish only tracked source files, preserving existing Git history."""
import json, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE='https://github.com/Galileu42/caissa.git'
TAG='v'+json.loads((ROOT/'version.json').read_text())['version']
FILES=['.gitignore','README.md','PUBLICAR_GITHUB.md','PUBLICAR_WINDOWS.bat','INICIAR_WINDOWS.bat','requirements.txt','app.js','chess.js','demo.csv','engine.py','index.html','launcher.py','server.py','style.css','test.js','test_server.py','test_training.js','test_updates.py','training.js','updates.py','version.json','.github/workflows/ci.yml','.github/workflows/release.yml','docs/ARCHITECTURE.md','docs/SECURITY.md','tests/README.md','tests/test_http.py','scripts/check.py','scripts/publish.py']
def git(*a,cwd=None): return subprocess.run(['git',*a],cwd=cwd,check=True,text=True)
if input(f'Publicar {TAG} em {REMOTE}? Digite SIM: ').strip()!='SIM': raise SystemExit('Cancelado')
with tempfile.TemporaryDirectory(prefix='caissa-publish-') as d:
    repo=Path(d)/'repo';git('clone',REMOTE,str(repo))
    for name in FILES:
        to=repo/name;to.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,to)
    subprocess.run([__import__('sys').executable,'scripts/check.py'],cwd=repo,check=True)
    git('add','--',*FILES,cwd=repo)
    if subprocess.run(['git','diff','--cached','--quiet'],cwd=repo).returncode: git('commit','-m',f'CAISSA {TAG}: auditoria e melhorias',cwd=repo)
    git('push','origin','HEAD:main',cwd=repo)
    git('fetch','--tags',cwd=repo)
    if subprocess.run(['git','rev-parse','--verify','refs/tags/'+TAG],cwd=repo,capture_output=True).returncode==0: raise SystemExit('Tag existente; não foi substituída.')
    git('tag',TAG,cwd=repo);git('push','origin',TAG,cwd=repo)
