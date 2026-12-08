"""Native Windows startup panel; owns only the local CAISSA process."""
import os, sys, json, time, subprocess, threading, queue, webbrowser, importlib.util
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
DATA.mkdir(exist_ok=True)
URL='http://127.0.0.1:8765/'
LOG=DATA/'launcher.log'
OPENER=build_opener(ProxyHandler({}))
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)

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

def apply_update():
    import updates
    try:
        return updates.apply_pending(),None
    except Exception as e:
        log('Atualização não instalada: '+str(e))
        return None,str(e)

def cli():
    if not probe(): apply_update()
    return subprocess.call([python_console(),str(ROOT/'server.py'),*sys.argv[1:]],cwd=ROOT)

def gui():
    import tkinter as tk
    from tkinter import messagebox
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError,OSError): pass
    root=tk.Tk();root.title('CAISSA | Inicializador');root.configure(bg='#171c22');root.resizable(False,False)
    width,height=500,390
    root.geometry(f'{width}x{height}+{max(0,(root.winfo_screenwidth()-width)//2)}+{max(0,(root.winfo_screenheight()-height)//2)}')
    lock=local_lock()
    if lock is None:
        root.withdraw()
        if probe(): webbrowser.open(URL)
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
    events=queue.Queue();proc=None;starting=True;ready=False;existing=False;busy_import=False;warning='';tick=0
    def report(t,d=''): events.put(('status',t,d))
    def worker():
        try:
            old=probe()
            if old:
                events.put(('existing',old));return
            report('Verificando atualização','Aplicando apenas pacotes previamente baixados e validados.')
            version,err=apply_update()
            if err: events.put(('warning',err))
            if importlib.util.find_spec('zstandard') is None:
                report('Instalando dependência','Preparando suporte ao banco de exercícios compactado.')
                with LOG.open('a',encoding='utf-8') as out:
                    subprocess.run([python_console(),'-m','pip','install','zstandard'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,timeout=300,check=True,creationflags=NO_WINDOW)
            report('Iniciando servidor local','Abrindo a academia e preparando Stockfish e exercícios.')
            with LOG.open('a',encoding='utf-8') as out:
                child=subprocess.Popen([python_console(),'-u',str(ROOT/'server.py'),'--no-browser','--managed'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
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
        nonlocal proc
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
    def open_app():
        if ready:webbrowser.open(URL)
    open_btn=button('Abrir academia',open_app,True);restart_btn=button('Reiniciar',restart);close_btn=button('Encerrar',close)
    open_btn.configure(state='disabled');restart_btn.configure(state='disabled')
    tk.Label(body,text='Dados locais preservados  •  Sem serviços em segundo plano do Windows',font=('Segoe UI',8),fg=muted,bg=bg,wraplength=440,justify='left').pack(anchor='w',pady=(8,0))
    root.protocol('WM_DELETE_WINDOW',close)
    def launch():
        nonlocal starting,ready,warning,existing
        starting=True;ready=False;existing=False;warning='';open_btn.configure(state='disabled');restart_btn.configure(state='disabled')
        threading.Thread(target=worker,daemon=True).start()
    def refresh_status():
        if ready:
            def check():
                status=probe()
                events.put(('health',status))
            threading.Thread(target=check,daemon=True).start()
        root.after(3000,refresh_status)
    def poll():
        nonlocal proc,starting,ready,existing,busy_import,tick,warning
        try:
            while True:
                e=events.get_nowait();kind=e[0]
                if kind=='status':title.set(e[1]);detail.set(e[2])
                elif kind=='warning':warning=e[1]
                elif kind=='child':proc=e[1]
                elif kind in ('ready','existing'):
                    starting=False;ready=True;existing=kind=='existing';title.set('CAISSA pronto')
                    detail.set('Versão '+str(e[1]['version'])+' · treinamento local disponível.'+(' Atualização não aplicada: '+warning if warning else ''))
                    open_btn.configure(state='normal');restart_btn.configure(state='disabled' if existing else 'normal')
                    webbrowser.open(URL);root.after(850,root.iconify)
                elif kind=='error':
                    stop_child();starting=False;ready=False;title.set('Não foi possível iniciar');detail.set(e[1]+'\nLog: data/launcher.log');restart_btn.configure(state='normal')
                elif kind=='health' and ready:
                    status=e[1]
                    if status:
                        job=status['job'];install=status.get('engine_install',{})
                        busy_import=job.get('phase') in ('download','import','indexing','verify') or install.get('phase') in ('download','verify')
                        detail.set('Versão '+str(status['version'])+' · '+format(status['count'],',').replace(',','.')+' exercícios\n'+(job.get('message') or 'Banco disponível.')+'\n'+(install.get('message') or ('Stockfish disponível.' if status['engine'] else 'Motor ainda não disponível.'))+('\nAtualização preparada: reinicie.' if status.get('pending') else ''))
                    elif proc and proc.poll() is not None:
                        ready=False;title.set('Servidor encerrado');detail.set('Use Reiniciar ou consulte data/launcher.log.');open_btn.configure(state='disabled')
        except queue.Empty:pass
        tick=(tick+9)%max(1,canvas.winfo_width()+100)
        w=canvas.winfo_width()
        canvas.coords(stripe,0 if ready else max(0,tick-100),0,w if ready else min(w,tick),8)
        root.after(85,poll)
    launch();poll();root.after(3000,refresh_status)
    try:root.mainloop()
    finally:stop_child();lock.close()
    return 0

def main():
    if os.name!='nt' or len(sys.argv)>1:return cli()
    try:return gui()
    except Exception as e:
        log('Inicializador gráfico: '+str(e))
        # If Tcl/Tk is unavailable, fall back to the original console path.
        if isinstance(e,(ImportError,)) or type(e).__name__=='TclError':
            return cli()
        raise

if __name__=='__main__':sys.exit(main())
