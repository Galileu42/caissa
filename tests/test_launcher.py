import sys, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import launcher, server
assert launcher.python_console()
with patch.object(launcher,'probe',return_value=None),patch.object(launcher,'apply_update') as update,patch.object(launcher.subprocess,'call',return_value=0) as run,patch.object(sys,'argv',['launcher.py','--no-browser']):
    assert launcher.cli()==0
    update.assert_called_once()
    assert run.call_args.args[0][-1]=='--no-browser'
with patch.object(launcher,'probe',return_value={'version':'test'}),patch.object(launcher,'apply_update') as update,patch.object(launcher.subprocess,'call',return_value=0):
    launcher.cli()
    update.assert_not_called()
if sys.platform=='win32':
    with tempfile.TemporaryDirectory() as tmp,patch.object(launcher,'DATA',Path(tmp)):
        handle=launcher.local_lock()
        assert handle is not None
        assert launcher.local_lock() is None
        handle.close()
        handle=launcher.local_lock();assert handle is not None;handle.close()
print('Launcher: argumentos CLI, proteção de atualização e trava Windows OK')
