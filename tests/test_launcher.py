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
    with tempfile.TemporaryDirectory(prefix='CAISSA desktop ') as tmp:
        folder=Path(tmp);link=folder/'CAISSA.lnk'
        assert launcher.ensure_desktop_shortcut(folder)
        assert link.is_file() and link.stat().st_size>0
        first=link.read_bytes()
        assert launcher.ensure_desktop_shortcut(folder)
        assert link.read_bytes()==first
        link.unlink()
        assert launcher.ensure_desktop_shortcut(folder) and link.is_file()
print('Launcher: argumentos CLI, proteção de atualização e trava Windows OK')

from unittest.mock import Mock
window=Mock()
launcher.launcher_visibility(window,False)
window.withdraw.assert_called_once()
window.iconify.assert_not_called()
window.deiconify.assert_not_called()
with patch.object(launcher.os,'name','nt'):
    launcher.launcher_visibility(window,True,False)
    window.deiconify.assert_called_once()
    window.attributes.assert_called_with('-toolwindow',False)
