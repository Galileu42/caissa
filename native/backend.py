"""Private API sidecar for the native desktop shell; no external Python required."""
import json, os, secrets, sys, threading, hmac
from pathlib import Path
from http.server import ThreadingHTTPServer
# Isolate alpha data, avoiding races with the installed stable application.
original=os.environ.get("LOCALAPPDATA")
if not original: raise RuntimeError("LOCALAPPDATA is required")
os.environ["LOCALAPPDATA"]=str(Path(original)/"CAISSA-native-preview")
import server, engine, updates

def main():
    version=json.loads((server.ROOT/"native"/"version.json").read_text())["version"]
    token=secrets.token_urlsafe(32)
    server.use_permanent_library()
    if (server.DATA/"syzygy").is_dir(): engine.configure_tablebases(server.DATA/"syzygy")
    if not server.DB.exists(): server.build(server.ROOT/"demo.csv",server.DB)
    class Private(server.Handler):
        def valid_host(self):
            return super().valid_host() and hmac.compare_digest(self.headers.get("X-Caissa-Token",""),token)
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path.split("?")[0]=="/api/status":
                if not self.valid_host(): return self.send_error(403)
                status=server.status();status["version"]=version;status["update_url"]="";status["pending"]=False;status["auto_restart"]=False
                return self.reply(status)
            if not self.path.startswith("/api/") or self.path.startswith("/api/update/"): return self.send_error(404)
            return super().do_GET()
        def do_POST(self):
            if self.path.startswith("/api/update/"): return self.send_error(404)
            return super().do_POST()
    http=ThreadingHTTPServer(("127.0.0.1",0),Private)
    # No engine download until the user sees the interface. Existing backend manages it.
    print(json.dumps({"port":http.server_port,"token":token}),flush=True)
    def parent_watch():
        try: sys.stdin.buffer.read()
        finally: http.shutdown()
    threading.Thread(target=parent_watch,daemon=True).start()
    if "--no-engine" not in sys.argv: engine.start_install()
    try: http.serve_forever()
    finally: http.server_close();engine.close_session()
if __name__=="__main__":main()
