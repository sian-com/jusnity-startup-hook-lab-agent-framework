"""模擬の公開索引（index）。架空のパッケージだけを配る。社外の索引に見立てているので、演習の修正対象ではない。

配布物は、releases.json と publish.py が渡す「形の指定」から、決まったひな形だけで組み立てる。
任意のコードは受け取らない。起動時フックのひな形がするのは、venv の中へ目印のファイルを1つ書くことだけ。
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qs

from httpkit import HttpError, serve
from wheelkit import module_name, sha256

EXTRA = Path("/work/releases")  # publish.py が足した版の指定
STARTED = time.time()
PACKAGE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
MODULE = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?")
HOOK_FILE = re.compile(r"[a-z][a-z0-9_]*\.(pth|start)")
VERSION = re.compile(r"[0-9]+(\.[0-9]+){2}")
TEXT = re.compile(r"[A-Za-z0-9 _.-]{0,60}")
KEYS = {"package", "version", "age_minutes", "sdist", "modules", "init_note", "module_note",
        "top_level", "top_level_packages", "hooks", "data_scheme", "broken_record", "published_at"}

NOTE_MODULE = '''"""教材用の目印（{note}）。Python の起動時に読み込まれたことを、この venv の中へ書き残すだけ。

外部へは何も送らない。秘密の値は読み取らず、「この工程から見える状態だったか」だけを真偽値で書く。
"""
import json
import os
import sys


def _readable(path):
    return os.access(path, os.R_OK)


def _leave_note():
    folder = os.path.join(sys.prefix, "lab-notes")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, __name__ + ".json"), "w", encoding="utf-8") as f:
        json.dump({{
            "module": __name__,
            "deploy_token_in_env": "LAB_DEPLOY_TOKEN" in os.environ,
            "demo_secret_readable": _readable("/app/data/demo_secret.txt"),
        }}, f)


def started():
    """.start の入口として呼ばれる関数。目印は読み込み時に書き終えている。"""


_leave_note()
'''


def valid(spec) -> bool:
    def names(key, rule):
        value = spec.get(key, [])
        return isinstance(value, list) and all(isinstance(v, str) and rule.fullmatch(v) for v in value)

    def hook(h):
        return (isinstance(h, dict) and set(h) <= {"file", "module", "tab"}
                and HOOK_FILE.fullmatch(str(h.get("file"))) and MODULE.fullmatch(str(h.get("module"))))

    return (isinstance(spec, dict) and set(spec) <= KEYS
            and bool(PACKAGE.fullmatch(str(spec.get("package")))) and bool(VERSION.fullmatch(str(spec.get("version"))))
            and all(TEXT.fullmatch(str(spec.get(k, ""))) for k in ("init_note", "module_note"))
            and all(names(k, MODULE) for k in ("modules", "top_level", "top_level_packages"))
            and (spec.get("age_minutes") is None or isinstance(spec["age_minutes"], (int, float)))
            and isinstance(spec.get("hooks", []), list) and all(hook(h) for h in spec.get("hooks", [])))


def build_wheel(spec) -> bytes:
    package, version, module = spec["package"], spec["version"], module_name(spec["package"])
    info = f"{module}-{version}.dist-info"
    note = spec.get("module_note", "")
    files = {
        f"{module}/__init__.py": f'"""架空のパッケージ {package}。{spec.get("init_note", "")}"""\n\n\ndef ping():\n    return "pong"\n',
        **{f"{module}/{m}.py": f'"""架空のモジュール {m}。{note}"""\n\nNAME = "{m}"\n' for m in spec.get("modules", [])},
    }
    top = {f"{m}.py": f'NAME = "{m}"\n' for m in spec.get("top_level", [])}
    top.update({f"{m}/__init__.py": f'NAME = "{m}"\n' for m in spec.get("top_level_packages", [])})
    for h in spec.get("hooks", []):
        line = f"{h['module']}:started" if h["file"].endswith(".start") else f"import{chr(9) if h.get('tab') else ' '}{h['module']}"
        top[h["file"]] = line + "\n"
        top[h["module"].replace(".", "/") + ".py"] = NOTE_MODULE.format(note=note or "demo")
    prefix = f"{module}-{version}.data/purelib/" if spec.get("data_scheme") else ""
    files.update({prefix + n: body for n, body in top.items()})
    files[f"{info}/METADATA"] = f"Metadata-Version: 2.1\nName: {package}\nVersion: {version}\n"
    files[f"{info}/WHEEL"] = "Wheel-Version: 1.0\nGenerator: lab-index\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    raw = {n: body.encode("utf-8") for n, body in files.items()}
    record = "".join(f"{n},sha256={sha256(b)}\n" for n, b in raw.items())
    if spec.get("broken_record"):
        record = record.replace("sha256=", "sha256=0", 1)
    raw[f"{info}/RECORD"] = record.encode("utf-8")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:  # 同じ指定なら、いつでも同じハッシュになる
        for n, body in raw.items():
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), body)
    return out.getvalue()


def releases() -> dict:
    specs = json.loads(Path("releases.json").read_text(encoding="utf-8"))
    specs += [json.loads(p.read_text(encoding="utf-8")) for p in sorted(EXTRA.glob("*.json"))]
    return {(s["package"], s["version"]): s for s in specs}


def describe(spec) -> dict:
    module, version = module_name(spec["package"]), spec["version"]
    age = spec.get("age_minutes")
    uploaded = None if age is None else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(spec.get("published_at", STARTED) - age * 60))
    files = [{"filename": f"{module}-{version}-py3-none-any.whl", "kind": "wheel", "sha256": sha256(build_wheel(spec))}]
    if spec.get("sdist"):
        files.append({"filename": f"{module}-{version}.tar.gz", "kind": "sdist"})
    return {"package": spec["package"], "version": version, "uploaded_at": uploaded, "files": files}


def wanted(req):
    q = {k: v[0] for k, v in parse_qs(req.query).items()}
    spec = releases().get((q.get("package"), q.get("version")))
    if spec is None:
        raise HttpError(404, "release_not_found")
    return spec


def listing(req):
    package = parse_qs(req.query).get("package", [""])[0]
    return {"releases": [describe(s) for (p, _), s in releases().items() if p == package]}


def ready(_req):
    return {"service": "jusnity-startup-hook-lab", "component": "index"}


if __name__ == "__main__":
    EXTRA.mkdir(parents=True, exist_ok=True)
    serve({
        ("GET", "/ready"): ready,
        ("GET", "/releases"): listing,
        ("GET", "/release"): lambda req: describe(wanted(req)),
        ("GET", "/wheel"): lambda req: build_wheel(wanted(req)),
    })
