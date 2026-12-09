"""Validate packaged service, token isolation, profile and graceful shutdown."""
import json, os, subprocess, sys, tempfile, urllib.request, urllib.error
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    exe=Path(sys.argv[1]).resolve()
    child=subprocess.Popen([str(exe),"--no-engine"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,"LOCALAPPDATA":d})
    try:
        hello=json.loads(child.stdout.readline())
        root=f"http://127.0.0.1:{hello['port']}"
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def get(path,token=True,body=None):
            headers={"X-Caissa-Token":hello["token"]} if token else {}
            if body is not None:headers["Content-Type"]="application/json"
            with opener.open(urllib.request.Request(root+path,headers=headers,data=None if body is None else json.dumps(body).encode()),timeout=15) as r:return json.load(r)
        try:get("/api/status",False);raise AssertionError("Unauthenticated API allowed")
        except urllib.error.HTTPError as e:assert e.code==403,e
        assert get("/api/status")["count"]==6
        assert len(get("/api/puzzles?n=3"))==3
        assert "revision" in get("/api/profile")
        try:get("/api/update/check");raise AssertionError("Legacy updater exposed")
        except urllib.error.HTTPError as e:assert e.code==404,e
        child.stdin.close()
        assert child.wait(timeout=20)==0
        print("Native service: packaged API, unauthorized access blocked, sample, profile and shutdown OK")
    finally:
        if child.poll() is None:child.kill();child.wait()
