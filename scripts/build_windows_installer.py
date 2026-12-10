"""Build a per-user Windows installer with an isolated CPython runtime (x64)."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import updates

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'dist');a=p.parse_args()
    if os.name!='nt' or sys.maxsize<2**32:raise SystemExit('Requires Windows x64 CPython')
    runtime=Path(sys.base_prefix)
    if not (runtime/'pythonw.exe').is_file() or not (runtime/'tcl').is_dir():raise SystemExit('Full CPython with Tcl/Tk required')
    compiler=shutil.which('ISCC.exe') or str(Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Inno Setup 6'/'ISCC.exe')
    if not Path(compiler).is_file():raise SystemExit('Inno Setup 6 not found')
    version=updates.version();output=a.output.resolve();output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='caissa-setup-') as tmp:
        tmp=Path(tmp);stage=tmp/'stage';stage.mkdir()
        for name in sorted(updates.FILES):
            src=ROOT/name
            if src.is_file():shutil.copy2(src,stage/name)
        shutil.copytree(runtime,stage/'runtime',ignore=shutil.ignore_patterns('__pycache__','*.pyc','.git','*.log'))
        subprocess.run([str(stage/'runtime'/'python.exe'),'-c','import tkinter, chess, zstandard, webview; print("Private runtime dependencies OK")'],cwd=stage,check=True,timeout=60)
        iss=tmp/'caissa.iss'
        iss.write_text(f'''[Setup]
AppId=Galileu42.Caissa.PrivateRuntime
AppName=CAISSA
AppVersion={version}
DefaultDirName={{localappdata}}\\CAISSA\\app
DefaultGroupName=CAISSA
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={output}
OutputBaseFilename=Caissa_Setup_x64_v{version}
Compression=lzma2
SolidCompression=yes
DisableProgramGroupPage=yes
UninstallDisplayName=CAISSA
[Files]
Source: "{stage}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{{group}}\\CAISSA"; Filename: "{{app}}\\runtime\\pythonw.exe"; Parameters: """{{app}}\\launcher.py"""; WorkingDir: "{{app}}"
[Run]
Filename: "{{app}}\\runtime\\pythonw.exe"; Parameters: """{{app}}\\launcher.py"""; Description: "Abrir CAISSA"; Flags: nowait postinstall skipifsilent
''',encoding='utf-8-sig')
        subprocess.run([compiler,str(iss)],check=True,timeout=900)
    print(output/f'Caissa_Setup_x64_v{version}.exe')

if __name__=='__main__':main()
