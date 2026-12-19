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
        assert launcher._shell_identity(shortcut=link,read_only=True)==launcher.APP_ID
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

# Native Windows verification: a withdrawn Tk window is not a visible top-level
# window; a minimized window would still be visible according to Win32.
if sys.platform=='win32':
    import tkinter as tk
    import ctypes
    from ctypes import wintypes
    user=ctypes.windll.user32
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
    user.GetAncestor.restype=wintypes.HWND
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    user.IsWindowVisible.restype=wintypes.BOOL
    user.IsIconic.argtypes=[wintypes.HWND]
    user.IsIconic.restype=wintypes.BOOL
    user.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int]
    user.GetWindowLongW.restype=ctypes.c_long
    root=tk.Tk()
    try:
        root.title('CAISSA - supervisor visibility test')
        root.geometry('320x180+100+100')
        launcher.launcher_visibility(root,True)
        root.update()
        def hwnd():
            result=user.GetAncestor(root.winfo_id(),2)
            assert result,'Native top-level HWND unavailable'
            return result
        assert user.IsWindowVisible(hwnd()),'Startup window not visible'
        assert launcher._shell_identity(hwnd=hwnd())
        assert launcher._shell_identity(hwnd=hwnd(),read_only=True)==launcher.APP_ID
        assert user.GetWindowLongW(hwnd(),-20)&0x80,'Startup window is not a tool window'
        launcher.launcher_visibility(root,False)
        root.update()
        assert root.state()=='withdrawn'
        assert not user.IsWindowVisible(hwnd()),'Supervisor still visible to Win32'
        assert not user.IsIconic(hwnd()),'Supervisor was minimized instead of withdrawn'
        launcher.launcher_visibility(root,True,False)
        root.update()
        assert user.IsWindowVisible(hwnd()),'Recovery window did not reappear'
        assert not user.GetWindowLongW(hwnd(),-20)&0x80,'Recovery window is still a tool window'
        print('Windows native: auxiliary startup, hidden supervisor and visible recovery window OK')
    finally:
        root.destroy()
