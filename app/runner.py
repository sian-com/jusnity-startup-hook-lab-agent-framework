"""導入工程（runner）：配布物を使い捨ての venv へ展開し、その環境の Python を起動する。"""
import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from deploy import deploy
from httpkit import serve
from wheelkit import installed_files, module_name, read_wheel


def start(python, code, cwd):
    p = subprocess.run([python, "-c", code], cwd=cwd, env=dict(os.environ), capture_output=True, text=True, timeout=20)
    return p.returncode == 0, p.stdout.strip()


def install(req):
    body = req.json_body()
    module = module_name(body["package"])
    files = installed_files(read_wheel(base64.b64decode(body["wheel"])))
    with tempfile.TemporaryDirectory(dir="/work") as d:
        venv = Path(d) / "venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True, timeout=30)
        site = next(venv.glob("lib/python3.*/site-packages"))
        for path, content in files.items():
            target = site / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        python = str(venv / "bin/python")
        # 1回目：導入したパッケージを import せずに、Python を起動するだけ
        started, _ = start(python, "print('python started')", d)
        notes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(venv.glob("lab-notes/*.json"))]
        # 2回目：パッケージが使えること
        imported, said = start(python, f"import {module}; print({module}.ping())", d)
    return {"started": started, "imported": imported and said == "pong", "startup_notes": notes}


def ready(_req):
    return {"service": "jusnity-startup-hook-lab", "component": "runner"}


if __name__ == "__main__":
    serve({("GET", "/ready"): ready, ("POST", "/install"): install, ("POST", "/deploy"): deploy})
