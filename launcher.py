"""Native Windows startup panel; owns only the local CAISSA process."""
import os, sys, json, time, subprocess, threading, queue, webbrowser, importlib.util, struct, zlib, ctypes, tempfile
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
DATA.mkdir(exist_ok=True)
URL='http://127.0.0.1:8765/'
LOG=DATA/'launcher.log'
OPENER=build_opener(ProxyHandler({}))
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)
APP_ID='Galileu42.Caissa.Desktop'
ICON=DATA/'caissa-v3.ico'
def app_identity():
    if os.name=='nt':
        set_id=ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        set_id.argtypes=[ctypes.c_wchar_p];set_id.restype=ctypes.c_long
        set_id(APP_ID)
def icon_file():
    # Native multi-resolution ICO; generated locally, no external files.
    if ICON.exists() and ICON.stat().st_size>1000:return ICON
    # Bold knight silhouette, high contrast at 16px; supersample each pixel.
    polygon=[(13,48),(14,42),(22,34),(33,25),(27,26),(19,33),(12,30),(9,24),(14,17),(23,12),(30,10),(34,5),(39,12),(46,15),(52,22),(55,32),(55,44),(53,48)]
    def inside(x,y,points):
        hit=False
        for (a,b),(c,d) in zip(points,points[1:]+points[:1]):
            if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:hit=not hit
        return hit
    def sample(x,y):
        if (x-max(13,min(51,x)))**2+(y-max(13,min(51,y)))**2>11**2:return (0,0,0,0)
        if (x-29)**2+(y-19)**2<1.9**2:return (24,39,28,255)
        if inside(x,y,polygon):
            if x>43 and y>23:return (143,188,102,255)
            return (199,232,153,255)
        if 11<x<55 and 50<y<56:return (180,219,133,255)
        return (24+int(y/16),39+int(y/14),28+int(y/20),255)
    def png(n):
        def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
        raw=bytearray()
        aa=3 if n<=64 else 2
        for j in range(n):
            raw.append(0)
            for i in range(n):
                pixels=[sample((i+(a+.5)/aa)*64/n,(j+(b+.5)/aa)*64/n) for a in range(aa) for b in range(aa)]
                alpha=sum(p[3] for p in pixels)
                raw.extend(tuple(round(sum(p[k]*p[3] for p in pixels)/alpha) if alpha else 0 for k in range(3))+(round(alpha/len(pixels)),))
        return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
    images=[(n,png(n)) for n in (16,24,32,48,64,128,256)]
    offset=6+16*len(images);entries=[];payload=[]
    for n,b in images:
        entries.append(struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(b),offset));payload.append(b);offset+=len(b)
    with tempfile.NamedTemporaryFile(dir=ICON.parent,prefix='caissa-icon-',delete=False) as out:
        out.write(struct.pack('<HHH',0,1,len(images))+b''.join(entries+payload));tmp=Path(out.name)
    try:os.replace(tmp,ICON)
    finally:tmp.unlink(missing_ok=True)
    return ICON
def _desktop_target():
    exe=Path(sys.executable).resolve()
    pythonw=exe.with_name('pythonw.exe')
    return pythonw if pythonw.is_file() else exe

def _shell_identity(*, hwnd=None, shortcut=None, read_only=False):
    """Assign the Shell's own AppUserModel properties, not just the window icon."""
    if os.name!='nt':return False
    import uuid
    from ctypes import wintypes as w
    class GUID(ctypes.Structure):
        _fields_=[('bytes',ctypes.c_ubyte*16)]
        @classmethod
        def parse(cls,value):return cls.from_buffer_copy(uuid.UUID(value).bytes_le)
    class KEY(ctypes.Structure):
        _fields_=[('fmtid',GUID),('pid',w.DWORD)]
    class VALUE(ctypes.Structure):
        _fields_=[('vt',w.WORD),('reserved',w.WORD*3),('payload',ctypes.c_void_p*2)]
    ole=ctypes.windll.ole32
    shell=ctypes.windll.shell32
    def check(hr):
        if hr<0:raise OSError(f'Windows Shell HRESULT 0x{hr & 0xffffffff:08x}')
    def method(obj,slot,restype,*args):
        vtable=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(restype,ctypes.c_void_p,*args)(vtable[slot])
    def release(obj):
        if obj:method(obj,2,w.ULONG)(obj)
    def key(pid):return KEY(GUID.parse('9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3'),pid)
    store=ctypes.c_void_p();link=ctypes.c_void_p()
    ole.CoInitializeEx.argtypes=[ctypes.c_void_p,w.DWORD];ole.CoInitializeEx.restype=ctypes.c_long
    hr=ole.CoInitializeEx(None,2)
    if hr<0 and hr & 0xffffffff!=0x80010106:check(hr)
    try:
        iid=GUID.parse('886d8eeb-8cf2-4446-8d02-cdba1dbdcf99')
        if hwnd:
            shell.SHGetPropertyStoreForWindow.argtypes=[w.HWND,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p)]
            shell.SHGetPropertyStoreForWindow.restype=ctypes.c_long
            check(shell.SHGetPropertyStoreForWindow(hwnd,ctypes.byref(iid),ctypes.byref(store)))
        else:
            clsid=GUID.parse('00021401-0000-0000-c000-000000000046')
            persist=GUID.parse('0000010b-0000-0000-c000-000000000046')
            ole.CoCreateInstance.argtypes=[ctypes.POINTER(GUID),ctypes.c_void_p,w.DWORD,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p)]
            ole.CoCreateInstance.restype=ctypes.c_long
            check(ole.CoCreateInstance(ctypes.byref(clsid),None,1,ctypes.byref(persist),ctypes.byref(link)))
            check(method(link,5,ctypes.c_long,w.LPCWSTR,w.DWORD)(link,str(shortcut),0 if read_only else 2))
            check(method(link,0,ctypes.c_long,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(iid),ctypes.byref(store)))
        ole.PropVariantClear.argtypes=[ctypes.POINTER(VALUE)];ole.PropVariantClear.restype=ctypes.c_long
        def get(pid):
            v=VALUE()
            try:
                check(method(store,5,ctypes.c_long,ctypes.POINTER(KEY),ctypes.POINTER(VALUE))(store,ctypes.byref(key(pid)),ctypes.byref(v)))
                return ctypes.wstring_at(v.payload[0]) if v.vt==31 and v.payload[0] else None
            finally:ole.PropVariantClear(ctypes.byref(v))
        if read_only:return get(5)
        if shortcut and get(5)==APP_ID:return True
        values=[(2,subprocess.list2cmdline([str(_desktop_target()),str(ROOT/'launcher.py')])),(3,str(icon_file())+',0'),(4,'CAISSA'),(5,APP_ID)] if hwnd else [(5,APP_ID)]
        for pid,value in values:
            # SetValue copies the input PROPVARIANT; keep the UTF-16 buffer alive for the call.
            buf=ctypes.create_unicode_buffer(value)
            v=VALUE();v.vt=31;v.payload[0]=ctypes.addressof(buf)
            check(method(store,6,ctypes.c_long,ctypes.POINTER(KEY),ctypes.POINTER(VALUE))(store,ctypes.byref(key(pid)),ctypes.byref(v)))
        # Window store changes are immediate; file store must be committed and saved.
        if shortcut:
            check(method(store,7,ctypes.c_long)(store))
            check(method(link,6,ctypes.c_long,w.LPCWSTR,w.BOOL)(link,str(shortcut),True))
        return True
    finally:
        release(store);release(link)
        if hr>=0:ole.CoUninitialize()

def ensure_desktop_shortcut(desktop_dir=None):
    """Create or repair our own .lnk, never overwrite an unrelated shortcut."""
    if os.name!='nt': return False
    try:
        target=_desktop_target()
        args=subprocess.list2cmdline([str(ROOT/'launcher.py')])
        icon=icon_file()
        powershell=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        env=os.environ.copy()
        env.update(CAISSA_LINK_TARGET=str(target),CAISSA_LINK_ARGS=args,CAISSA_LINK_ROOT=str(ROOT),CAISSA_LINK_ICON=str(icon),CAISSA_LINK_DESKTOP=str(desktop_dir) if desktop_dir is not None else '')
        script=r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ws = New-Object -ComObject WScript.Shell
$desktop = $env:CAISSA_LINK_DESKTOP
if ([string]::IsNullOrWhiteSpace($desktop)) { $desktop = $ws.SpecialFolders.Item('Desktop') }
if (-not (Test-Path -LiteralPath $desktop -PathType Container)) { throw 'Desktop folder unavailable' }
$path = Join-Path $desktop 'CAISSA.lnk'
$description = 'CAISSA - Academia de xadrez'
$shortcut = $ws.CreateShortcut($path)
$icon = $env:CAISSA_LINK_ICON + ',0'
if (Test-Path -LiteralPath $path) {
  if ($shortcut.Description -ne $description -and ($shortcut.TargetPath -ne $env:CAISSA_LINK_TARGET -or $shortcut.Arguments -ne $env:CAISSA_LINK_ARGS)) {
    throw 'Existing CAISSA.lnk is not managed by CAISSA'
  }
  if ($shortcut.TargetPath -eq $env:CAISSA_LINK_TARGET -and $shortcut.Arguments -eq $env:CAISSA_LINK_ARGS -and $shortcut.WorkingDirectory -eq $env:CAISSA_LINK_ROOT -and $shortcut.IconLocation -eq $icon -and $shortcut.Description -eq $description) { [Console]::WriteLine($path); exit 0 }
}
$shortcut.TargetPath = $env:CAISSA_LINK_TARGET
$shortcut.Arguments = $env:CAISSA_LINK_ARGS
$shortcut.WorkingDirectory = $env:CAISSA_LINK_ROOT
$shortcut.IconLocation = $icon
$shortcut.Description = $description
$shortcut.Save()
[Console]::WriteLine($path)
"""
        # Encode the static script; paths are supplied as environment values, not code.
        import base64
        encoded=base64.b64encode(script.encode('utf-16-le')).decode('ascii')
        result=subprocess.run([str(powershell),'-NoLogo','-NoProfile','-NonInteractive','-EncodedCommand',encoded],env=env,cwd=ROOT,creationflags=NO_WINDOW,capture_output=True,timeout=20,check=True)
        path=Path(result.stdout.decode('utf-8',errors='replace').strip()) if desktop_dir is None else Path(desktop_dir)/'CAISSA.lnk'
        return _shell_identity(shortcut=path)
    except Exception as e:
        log('Atalho da area de trabalho: '+str(e))
        return False


def startup_shortcut(enabled=None):
    """Explicit per-user opt-in to start CAISSA with Windows; no admin or service."""
    if os.name!='nt':return {'supported':False,'enabled':False}
    appdata=os.environ.get('APPDATA')
    if not appdata:return {'supported':False,'enabled':False}
    folder=Path(appdata)/'Microsoft'/'Windows'/'Start Menu'/'Programs'/'Startup'
    path=folder/'CAISSA.lnk'
    if not folder.is_dir():return {'supported':False,'enabled':False}
    if enabled is None:return {'supported':True,'enabled':path.is_file()}
    if enabled is True:
        if not ensure_desktop_shortcut(folder):raise ValueError('Não foi possível criar atalho de inicialização')
    elif enabled is False and path.is_file():
        # Inspect the link before deleting anything; don't remove unrelated shortcuts.
        import base64
        env={**os.environ,'CAISSA_STARTUP_LINK':str(path),'CAISSA_STARTUP_ROOT':str(ROOT)}
        script=r"""
$ErrorActionPreference='Stop'
$ws=New-Object -ComObject WScript.Shell
$link=$ws.CreateShortcut($env:CAISSA_STARTUP_LINK)
if ($link.Description -ne 'CAISSA - Academia de xadrez' -or $link.WorkingDirectory -ne $env:CAISSA_STARTUP_ROOT) { throw 'Atalho não gerenciado pelo CAISSA' }
Remove-Item -LiteralPath $env:CAISSA_STARTUP_LINK
"""
        powershell=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        subprocess.run([str(powershell),'-NoLogo','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16-le')).decode('ascii')],env=env,cwd=ROOT,creationflags=NO_WINDOW,capture_output=True,timeout=20,check=True)
    return {'supported':True,'enabled':path.is_file()}

def keep_recent_running():
    try:
        with OPENER.open(URL+'api/broadcast/recent/status',timeout=1) as r:
            d=json.loads(r.read(65536))
        return d.get('enabled') is True
    except (OSError,ValueError):return False


def native_icon(window):
    if os.name!='nt':return
    try:
        from System import Action
        from System.Drawing import Icon
        form=window.native
        def change():
            form.Icon=Icon(str(ICON))
            form.ShowIcon=True
        form.Invoke(Action(change))
        return _shell_identity(hwnd=int(form.Handle.ToInt64()))
    except Exception as e:
        log('Ícone da janela: '+str(e))
        # Win32 fallback, with pointer-size-safe function signatures.
        try:
            from ctypes import wintypes
            user=ctypes.windll.user32
            user.FindWindowW.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR];user.FindWindowW.restype=wintypes.HWND
            user.LoadImageW.argtypes=[wintypes.HINSTANCE,wintypes.LPCWSTR,wintypes.UINT,ctypes.c_int,ctypes.c_int,wintypes.UINT];user.LoadImageW.restype=wintypes.HANDLE
            user.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM];user.SendMessageW.restype=ctypes.c_ssize_t
            hwnd=user.FindWindowW(None,'CAISSA — Academia de xadrez')
            if hwnd:
                user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
                pid=wintypes.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
                if pid.value!=os.getpid():return False
                for kind,size in ((0,16),(1,32)):
                    h=user.LoadImageW(None,str(ICON),1,size,size,0x10)
                    if h:user.SendMessageW(hwnd,0x80,kind,h)
                return _shell_identity(hwnd=hwnd)
        except Exception as err:log('Ícone Win32: '+str(err))
    return False
def desktop(smoke=False):
    app_identity();icon_file()
    if not smoke:ensure_desktop_shortcut()
    import webview
    webview.settings['ALLOW_DOWNLOADS']=True
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER']=True
    # Dedicated Edge WebView2 window; no JS-to-Python bridge exposed.
    options={'width':1320,'height':870,'min_size':(800,600),'background_color':'#15171b','confirm_close':not smoke}
    if smoke:window=webview.create_window('CAISSA — Academia de xadrez',html='<html><body>CAISSA desktop test</body></html>',**options)
    else:window=webview.create_window('CAISSA — Academia de xadrez',URL,**options)
    result=[]
    def shown():result.append(native_icon(window))
    window.events.shown+=shown
    def verify():
        end=time.monotonic()+25
        while not result and time.monotonic()<end:time.sleep(.1)
        time.sleep(.5);window.destroy()
    webview.start(verify if smoke else None,gui='edgechromium',private_mode=False,storage_path=str(DATA/'webview'))
    return (0 if any(result) else 1) if smoke else 0

def python_console():
    path=Path(sys.executable)
    other=path.with_name('python.exe')
    return str(other if path.name.lower()=='pythonw.exe' and other.is_file() else path)

def probe(timeout=1):
    try:
        with OPENER.open(URL+'api/status',timeout=timeout) as r:
            d=json.loads(r.read(1024*1024))
        return d if isinstance(d,dict) and all(k in d for k in ('version','job','engine','count','themes')) else None
    except (OSError,ValueError): return None

def local_lock():
    import msvcrt
    handle=(DATA/'launcher.lock').open('a+b')
    handle.seek(0,2)
    if handle.tell()==0: handle.write(b'0');handle.flush()
    handle.seek(0)
    try: msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        handle.close();return None
    return handle

def log(msg):
    with LOG.open('a',encoding='utf-8') as out: out.write(time.strftime('%Y-%m-%d %H:%M:%S ')+str(msg)+'\n')

def should_restart(status,existing,busy):
    return bool(status and not existing and not busy and status.get('pending') and status.get('restart_requested'))

def apply_update():
    import updates
    try:
        return updates.apply_pending(),None
    except Exception as e:
        log('Atualização não instalada: '+str(e))
        return None,str(e)

def cli():
    if not probe():
        apply_update()
        if not sys.argv[1:]:subprocess.call([python_console(),str(ROOT/'server.py'),'--prepare-library'],cwd=ROOT)
    return subprocess.call([python_console(),str(ROOT/'server.py'),*sys.argv[1:]],cwd=ROOT)

def launcher_visibility(root,visible,auxiliary=True):
    """Withdraw the supervisor instead of minimizing it to the Windows taskbar."""
    if visible:
        root.deiconify()
        if os.name=='nt':
            root.attributes('-toolwindow',bool(auxiliary))
    else:
        root.withdraw()

def gui():
    import tkinter as tk
    from tkinter import messagebox
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError,OSError): pass
    app_identity();icon_file()
    root=tk.Tk();root.iconbitmap(str(ICON));root.title('CAISSA | Inicializador');root.configure(bg='#171c22');root.resizable(False,False)
    width,height=500,390
    root.geometry(f'{width}x{height}+{max(0,(root.winfo_screenwidth()-width)//2)}+{max(0,(root.winfo_screenheight()-height)//2)}')
    root.attributes('-toolwindow',True)
    lock=local_lock()
    if lock is None:
        root.withdraw()
        if probe(): messagebox.showinfo('CAISSA','O CAISSA já está aberto. Use sua janela na barra de tarefas.',parent=root)
        else: messagebox.showinfo('CAISSA','Outra instância está inicializando. Use a janela já aberta.',parent=root)
        root.destroy();return 0
    bg='#171c22';muted='#aeb8c3';accent='#b5dc91'
    header=tk.Frame(root,bg=bg);header.pack(fill='x',padx=26,pady=(23,12))
    logo=tk.Canvas(header,width=54,height=54,bg=bg,highlightthickness=0)
    logo.pack(side='left',padx=(0,13));logo.create_rectangle(2,2,52,52,fill='#33463a',outline='')
    logo.create_polygon(14,43,14,35,23,24,14,28,10,23,17,13,26,10,28,5,34,12,41,18,44,31,44,43,fill=accent,outline='#23382a',width=1)
    brand=tk.Frame(header,bg=bg);brand.pack(side='left')
    tk.Label(brand,text='caissa',font=('Segoe UI',26,'bold'),fg='#f5f4ed',bg=bg).pack(anchor='w')
    tk.Label(brand,text='ACADEMIA DE XADREZ  /  INICIALIZADOR',font=('Segoe UI',9),fg=muted,bg=bg).pack(anchor='w')
    tk.Frame(root,bg='#35404b',height=1).pack(fill='x',padx=26)
    body=tk.Frame(root,bg=bg);body.pack(fill='both',expand=True,padx=26,pady=(17,7))
    title=tk.StringVar(value='Preparando o CAISSA…');detail=tk.StringVar(value='Verificando instalação e componentes locais.')
    tk.Label(body,textvariable=title,font=('Segoe UI',14,'bold'),fg='#f5f4ed',bg=bg,anchor='w').pack(fill='x')
    tk.Label(body,textvariable=detail,font=('Segoe UI',10),fg=muted,bg=bg,wraplength=440,justify='left',anchor='w').pack(fill='x',pady=(8,12))
    canvas=tk.Canvas(body,height=8,bg='#2c343d',highlightthickness=0);canvas.pack(fill='x')
    stripe=canvas.create_rectangle(0,0,100,8,fill=accent,outline='')
    buttons=tk.Frame(body,bg=bg);buttons.pack(fill='x',pady=(17,6))
    def button(text,command,primary=False):
        b=tk.Button(buttons,text=text,command=command,font=('Segoe UI',10,'bold'),bg=accent if primary else '#2c343d',fg='#16251b' if primary else '#f5f4ed',activebackground='#8ab36c',relief='flat',padx=12,pady=8)
        b.pack(side='left',padx=(0,6));return b
    events=queue.Queue();proc=None;desktop_proc=None;starting=True;ready=False;existing=False;busy_import=False;warning='';tick=0
    def report(t,d=''): events.put(('status',t,d))
    def worker():
        try:
            old=probe()
            if old:
                events.put(('existing',old));return
            report('Verificando atualização','Aplicando apenas pacotes previamente baixados e validados.')
            version,err=apply_update()
            if err: events.put(('warning',err))
            ensure_desktop_shortcut()
            if importlib.util.find_spec('zstandard') is None:
                report('Instalando dependência','Preparando suporte ao banco de exercícios compactado.')
                with LOG.open('a',encoding='utf-8') as out:
                    subprocess.run([python_console(),'-m','pip','install','zstandard'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,timeout=300,check=True,creationflags=NO_WINDOW)
            if importlib.util.find_spec('webview') is None:
                report('Instalando janela desktop','Preparando o componente nativo WebView2.')
                with LOG.open('a',encoding='utf-8') as out:
                    subprocess.run([python_console(),'-m','pip','install','pywebview==6.1'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,timeout=300,check=True,creationflags=NO_WINDOW)
            report('Verificando biblioteca','Aplicando transferência pendente, se houver. Não desconecte o disco.')
            with LOG.open('a',encoding='utf-8') as out:
                maintenance=subprocess.run([python_console(),'-u',str(ROOT/'server.py'),'--prepare-library'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
            if maintenance.returncode:events.put(('warning','Transferência não concluída; consulte a biblioteca e o log.'))
            report('Iniciando servidor local','Abrindo a academia e preparando Stockfish e exercícios.')
            with LOG.open('a',encoding='utf-8') as out:
                child=subprocess.Popen([python_console(),'-u',str(ROOT/'server.py'),'--no-browser','--managed'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW,env={**os.environ,'CAISSA_AUTO_RESTART':'1'})
            events.put(('child',child))
            deadline=time.monotonic()+75
            while time.monotonic()<deadline:
                if child.poll() is not None: raise RuntimeError('O servidor encerrou. Consulte launcher.log.')
                status=probe()
                if status: events.put(('ready',status));return
                time.sleep(.35)
            raise RuntimeError('Servidor não respondeu no prazo. Consulte launcher.log.')
        except Exception as e:
            log(e);events.put(('error',str(e)))
    def stop_child():
        nonlocal proc,desktop_proc
        if desktop_proc and desktop_proc.poll() is None:
            desktop_proc.terminate()
            try:desktop_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:desktop_proc.kill();desktop_proc.wait(timeout=5)
        desktop_proc=None
        if proc and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait(timeout=5)
        proc=None
    def close():
        if starting:
            messagebox.showinfo('CAISSA','A inicialização ainda está em andamento. Aguarde esta etapa terminar.',parent=root);return
        if proc and proc.poll() is None:
            msg='Encerrar o servidor local e fechar o inicializador?'
            if busy_import: msg='Há uma instalação de componentes em andamento. Encerrar agora poderá exigir retomar a importação ou o download. Continuar?'
            if not messagebox.askyesno('CAISSA',msg,parent=root):return
        stop_child();root.destroy()
    def restart():
        if starting or existing:return
        if busy_import and not messagebox.askyesno('CAISSA','Interromper a instalação em andamento e reiniciar?',parent=root):return
        stop_child();launch()
    def restart_for_update():
        nonlocal ready
        ready=False
        launcher_visibility(root,False);title.set('Atualizando CAISSA');detail.set('Salvando a instalação e reabrindo a academia…')
        stop_child()
        # Start a fresh launcher after applying the update; the next process must use the new code.
        root.destroy()
    restart_after_exit=False
    def open_app():
        nonlocal desktop_proc
        if not ready:return
        if desktop_proc and desktop_proc.poll() is None:
            # Restore the dedicated native window when the launcher is clicked.
            try:
                from ctypes import wintypes
                user=ctypes.windll.user32;user.FindWindowW.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR];user.FindWindowW.restype=wintypes.HWND
                user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];user.SetForegroundWindow.argtypes=[wintypes.HWND]
                hwnd=user.FindWindowW(None,'CAISSA — Academia de xadrez')
                if hwnd:user.ShowWindow(hwnd,9);user.SetForegroundWindow(hwnd)
            except Exception:pass
            return
        with LOG.open('a',encoding='utf-8') as out:
            desktop_proc=subprocess.Popen([sys.executable,str(ROOT/'launcher.py'),'--desktop'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
        launcher_visibility(root,False)
    def browser_fallback():
        if ready:
            webbrowser.open(URL)
            # Keep a visible recovery window when the user explicitly chooses a browser.
            launcher_visibility(root,True,False)
    open_btn=button('Abrir academia',open_app,True);restart_btn=button('Reiniciar',restart);close_btn=button('Encerrar',close)
    fallback_btn=button('Navegador',browser_fallback);fallback_btn.configure(state='disabled')
    open_btn.configure(state='disabled');restart_btn.configure(state='disabled')
    tk.Label(body,text='Dados locais preservados • Encerrar interrompe a coleta',font=('Segoe UI',8),fg=muted,bg=bg,wraplength=440,justify='left').pack(anchor='w',pady=(8,0))
    root.protocol('WM_DELETE_WINDOW',close)
    def launch():
        nonlocal starting,ready,warning,existing
        starting=True;ready=False;existing=False;warning='';open_btn.configure(state='disabled');restart_btn.configure(state='disabled');launcher_visibility(root,True)
        threading.Thread(target=worker,daemon=True).start()
    def refresh_status():
        if ready:
            def check():
                status=probe()
                events.put(('health',status))
            threading.Thread(target=check,daemon=True).start()
        root.after(3000,refresh_status)
    def poll():
        nonlocal proc,desktop_proc,starting,ready,existing,busy_import,tick,warning,restart_after_exit
        try:
            while True:
                e=events.get_nowait();kind=e[0]
                if kind=='status':title.set(e[1]);detail.set(e[2])
                elif kind=='warning':warning=e[1]
                elif kind=='child':proc=e[1]
                elif kind in ('ready','existing'):
                    starting=False;ready=True;existing=kind=='existing';title.set('CAISSA pronto')
                    detail.set('Versão '+str(e[1]['version'])+' · treinamento local disponível.'+(' Atualização não aplicada: '+warning if warning else ''))
                    open_btn.configure(state='normal');fallback_btn.configure(state='normal');restart_btn.configure(state='disabled' if existing else 'normal')
                    try:open_app()
                    except Exception as exc:
                        log('Falha ao abrir janela: '+str(exc));title.set('Falha ao abrir janela desktop');detail.set(str(exc));launcher_visibility(root,True,False)
                elif kind=='error':
                    stop_child();starting=False;ready=False;title.set('Não foi possível iniciar');detail.set(e[1]+'\nLog: data/launcher.log');restart_btn.configure(state='normal');launcher_visibility(root,True,False)
                elif kind=='health' and ready:
                    status=e[1]
                    if status:
                        job=status['job'];install=status.get('engine_install',{})
                        busy_import=job.get('phase') in ('download','import','indexing','verify') or install.get('phase') in ('download','verify')
                        if should_restart(status,existing,busy_import):
                            restart_after_exit=True;restart_for_update();return
                        detail.set('Versão '+str(status['version'])+' · '+format(status['count'],',').replace(',','.')+' exercícios\n'+(job.get('message') or 'Banco disponível.')+'\n'+(install.get('message') or ('Stockfish disponível.' if status['engine'] else 'Motor ainda não disponível.'))+('\nAtualização pronta; reinício automático aguardando componentes.' if status.get('restart_requested') else '\nAtualização preparada.' if status.get('pending') else ''))
                    elif proc and proc.poll() is not None:
                        ready=False;title.set('Servidor encerrado');detail.set('Use Reiniciar ou consulte data/launcher.log.');open_btn.configure(state='disabled');launcher_visibility(root,True,False)
        except queue.Empty:pass
        if desktop_proc and desktop_proc.poll() is not None and ready and not starting:
            if desktop_proc.returncode:
                title.set('Falha ao abrir janela desktop');detail.set('Confira data/launcher.log. Use Navegador como alternativa.');launcher_visibility(root,True,False)
            elif not busy_import and not existing and not keep_recent_running():
                stop_child();root.destroy();return
            elif not existing and keep_recent_running():
                title.set('Coleta de partidas em segundo plano');detail.set('O servidor continua ativo. Use Abrir academia para voltar ou Encerrar para desligar.');launcher_visibility(root,True,False)
            else:
                title.set('Componentes em instalação' if busy_import else 'Servidor local já aberto');launcher_visibility(root,True,False)
            desktop_proc=None
        tick=(tick+9)%max(1,canvas.winfo_width()+100)
        w=canvas.winfo_width()
        canvas.coords(stripe,0 if ready else max(0,tick-100),0,w if ready else min(w,tick),8)
        root.after(85,poll)
    launch();poll();root.after(3000,refresh_status)
    try:root.mainloop()
    finally:stop_child();lock.close()
    if restart_after_exit:
        version,err=apply_update()
        if err:log('Reinício após falha de atualização: '+err)
        # Lock is released before spawning; the new launcher opens the updated desktop.
        with LOG.open('a',encoding='utf-8') as out:
            subprocess.Popen([sys.executable,str(ROOT/'launcher.py')],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
    return 0

def main():
    if sys.argv[1:]==['--rollback']:
        if probe():
            print('Feche todas as janelas do CAISSA antes de retornar à versão anterior.');return 1
        lock=local_lock() if os.name=='nt' else None
        if os.name=='nt' and lock is None:
            print('Outra instância está em execução.');return 1
        try:
            import updates
            previous=updates.previous_version()
            if not previous:print('Nenhuma cópia anterior completa disponível.');return 1
            if input('Digite RETORNAR para restaurar a versão '+previous+' (dados preservados): ').strip()!='RETORNAR':return 1
            print('Versão restaurada: '+updates.rollback_previous());return 0
        except Exception as e:print('Rollback não concluído: '+str(e));return 1
    if os.name=='nt' and sys.argv[1:] in (['--desktop'],['--desktop-smoke']):
        try:return desktop(smoke=sys.argv[1:] == ['--desktop-smoke'])
        except Exception as e:log('Desktop: '+str(e));return 1
    if os.name!='nt' or len(sys.argv)>1:return cli()
    try:return gui()
    except Exception as e:
        log('Inicializador gráfico: '+str(e))
        # If Tcl/Tk is unavailable, fall back to the original console path.
        if isinstance(e,(ImportError,)) or type(e).__name__=='TclError':
            return cli()
        raise

if __name__=='__main__':sys.exit(main())
