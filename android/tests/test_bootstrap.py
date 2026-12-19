"""Host-level smoke test; not a replacement for an ARM64 Android device test."""
import importlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
import urllib.request
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "android/app/src/main/python"))
import caissa_android

class BootstrapTest(unittest.TestCase):
    def test_session_and_offline_database(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("server.py", "engine.py", "updates.py", "launcher.py", "index.html", "app.js", "chess.js", "training.js", "style.css", "demo.csv", "version.json"):
                shutil.copy(ROOT / name, folder)
            sys.path.insert(0, folder)
            server = importlib.import_module("server")
            for name in ("broadcast_loop", "recent_loop", "discovery_loop", "catalogue_loop", "catalogue_backup_loop"):
                setattr(server, name, lambda: None)
            token = "abc" * 20
            port = caissa_android.start(folder, folder, token)
            def request(path, auth=True, data=None):
                req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data)
                if auth:
                    req.add_header("Cookie", "caissa_session=" + token)
                return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=10)
            try:
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    request("/api/status", False)
                self.assertEqual(ctx.exception.code, 403)
                with request("/api/status") as reply:
                    status = json.load(reply)
                self.assertTrue(status["demo"])
                self.assertGreater(status["count"], 0)
                self.assertEqual(status["update_url"], "")
                with request("/") as reply:
                    self.assertIn(b"CAISSA", reply.read())
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    request("/api/update/config", data=b"{}")
                self.assertEqual(ctx.exception.code, 403)
            finally:
                caissa_android._httpd.shutdown()
                caissa_android._httpd.server_close()

if __name__ == "__main__":
    unittest.main()
