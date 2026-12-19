"""Private, authenticated loopback backend for the Android shell."""
import os
import secrets
import sys
import threading
from http.cookies import SimpleCookie, CookieError
from pathlib import Path
from urllib.parse import urlsplit

_lock = threading.Lock()
_httpd = None
_token = None

def start(core, native_dir, token):
    global _httpd, _token
    with _lock:
        if _httpd is not None:
            if not secrets.compare_digest(_token, token):
                raise RuntimeError("Sessão Android inválida")
            return _httpd.server_port
        if len(token) < 32:
            raise ValueError("Token de sessão inválido")
        sys.path.insert(0, core)
        try:
            import certifi
            os.environ["SSL_CERT_FILE"] = certifi.where()
        except ImportError:
            pass
        import server
        import engine
        import updates
        sf = Path(native_dir) / "libstockfish.so"
        engine.binary = lambda: str(sf) if sf.is_file() and os.access(sf, os.X_OK) else None
        updates.config = lambda: {"url": ""}
        if not server.DB.exists():
            server.build(server.ROOT / "demo.csv", server.DB)
        server.load_library_location()
        if (server.DATA / "syzygy").is_dir():
            engine.configure_tablebases(server.DATA / "syzygy")
        class AndroidHandler(server.Handler):
            def authorized(self):
                try:
                    cookie = SimpleCookie(self.headers.get("Cookie", ""))
                    session = cookie.get("caissa_session")
                    return session is not None and secrets.compare_digest(session.value, token)
                except (CookieError, TypeError):
                    return False
            def do_GET(self):
                if not self.authorized() or not self.valid_host():
                    return self.send_error(403)
                if urlsplit(self.path).path == "/api/update/check":
                    return self.reply({"configured": False, "available": False, "pending": False, "android": True})
                return super().do_GET()
            def do_POST(self):
                if not self.authorized() or not self.valid_host():
                    return self.send_error(403)
                path = urlsplit(self.path).path
                if path.startswith("/api/update/") or path in ("/api/broadcast/startup", "/api/engine/install", "/api/library/move"):
                    return self.reply({"error": "Recurso exclusivo da versão desktop. Atualize o APK pelo canal oficial."}, 403)
                return super().do_POST()
        # Stable origin so browser-local preferences persist across launches.
        _httpd = server.ThreadingHTTPServer(("127.0.0.1", 8765), AndroidHandler)
        _token = token
        threading.Thread(target=_httpd.serve_forever, daemon=True, name="Caissa-HTTP").start()
        engine.start_install()
        # No unsolicited multi-GB download on mobile data.
        for name in ("broadcast_loop", "recent_loop", "discovery_loop", "catalogue_loop", "catalogue_backup_loop"):
            threading.Thread(target=getattr(server, name), daemon=True, name=name).start()
        return _httpd.server_port
