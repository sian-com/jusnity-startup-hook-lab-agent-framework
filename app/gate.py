"""導入受付（gate）：採用審査・導入（ビルド）・配備の入口。ホストへ公開するのはこのサービスだけ。"""
import base64
import hmac
import json
import os
import re
import threading
from pathlib import Path
from urllib.parse import urlencode

from adoption import manifest, review, startup_files
from httpkit import HttpError, fetch, fetch_json, serve
from wheelkit import BadWheel, sha256

INDEX, RUNNER, DEPLOY = (os.environ[k] for k in ("INDEX_URL", "RUNNER_URL", "DEPLOY_URL"))
TOKENS = {"developer": os.environ["LAB_DEV_TOKEN"], "viewer": os.environ["LAB_VIEWER_TOKEN"]}
POLICY = json.loads(Path("policy.json").read_text(encoding="utf-8"))
LOCK, BUILDS = Path("/state/lock.json"), Path("/state/builds.json")
PACKAGE, VERSION = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*"), re.compile(r"[0-9]+(\.[0-9]+){2}")
busy = threading.Lock()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    part = path.with_suffix(".part")
    part.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(part, path)


# ---- 認証 ----
def role_of(req, *allowed):
    kind, _, token = (req.headers.get("Authorization") or "").partition(" ")
    role = None
    for name, known in TOKENS.items():
        if kind == "Bearer" and token and hmac.compare_digest(token.encode(), known.encode()):
            role = name
    if role is None:
        raise HttpError(401, "authentication_required")
    if role not in allowed:
        raise HttpError(403, "role_not_allowed")
    return role


def text_field(body, key, rule):
    value = body.get(key)
    if not isinstance(value, str) or not rule.fullmatch(value):
        raise HttpError(422, f"invalid_{key}")
    return value


# ---- 索引から取り寄せる ----
def download(package, version):
    """索引にある版の説明と wheel を取る。無ければ 404。"""
    q = urlencode({"package": package, "version": version})
    status, release = fetch_json(f"{INDEX}/release?{q}")
    if status != 200:
        raise HttpError(404, "release_not_found")
    status, data = fetch(f"{INDEX}/wheel?{q}")
    if status != 200:
        raise HttpError(502, "wheel_not_available")
    return release, data


def index_hash(release):
    return next((f.get("sha256") for f in release["files"] if f["kind"] == "wheel"), None)


# ---- API ----
def ready(_req):
    for base in (INDEX, RUNNER, DEPLOY):
        status, _ = fetch(f"{base}/ready", timeout=5)
        if status != 200:
            raise HttpError(503, "starting")
    return {"service": "jusnity-startup-hook-lab", "component": "gate", "seed": "startup-hook-v1"}


def me(req):
    return {"role": role_of(req, "developer", "viewer")}


def show_lock(req):
    role_of(req, "developer", "viewer")
    return {"packages": {p: {"version": e["version"], "sha256": e["sha256"]} for p, e in load(LOCK).items()}}


def show_releases(req):
    role_of(req, "developer", "viewer")
    package = req.query.removeprefix("package=")
    if not PACKAGE.fullmatch(package):
        raise HttpError(422, "invalid_package")
    return fetch_json(f"{INDEX}/releases?{urlencode({'package': package})}")[1]


def propose(req):
    """採用審査。通った版だけをロックへ書く。"""
    role_of(req, "developer")
    body = req.json_body()
    package, version = text_field(body, "package", PACKAGE), text_field(body, "version", VERSION)
    release, data = download(package, version)
    with busy:
        lock = load(LOCK)
        try:
            files = manifest(data)
            reasons = review(package, release, data, lock.get(package), POLICY)
        except BadWheel:
            files, reasons = {}, ["bad_wheel"]
        if not reasons:
            has_sdist = any(f["kind"] == "sdist" for f in release["files"])
            lock[package] = {"version": version, "sha256": sha256(data), "sdist": has_sdist, "files": files}
            save(LOCK, lock)
    return {"package": package, "version": version, "decision": "rejected" if reasons else "accepted", "reasons": reasons,
            "uploaded_at": release["uploaded_at"], "startup_files": startup_files(files)}


def build(req):
    """ロックにある版を取り寄せ、導入工程（runner）で導入して Python を起動する。"""
    role_of(req, "developer")
    package = text_field(req.json_body(), "package", PACKAGE)
    entry = load(LOCK).get(package)
    if entry is None:
        raise HttpError(404, "package_not_locked")
    release, data = download(package, entry["version"])
    digest = sha256(data)
    answer = {"package": package, "version": entry["version"], "sha256": digest}
    if digest != index_hash(release):  # 取り寄せたものを、索引が返すハッシュと照合する
        return {**answer, "status": "refused", "reasons": ["hash_mismatch"], "startup_notes": []}
    status, result = fetch_json(f"{RUNNER}/install", {"package": package, "wheel": base64.b64encode(data).decode()})
    if status != 200:
        raise HttpError(502, "install_failed")
    with busy:
        done = result["started"] and result["imported"]
        if done:
            save(BUILDS, {**load(BUILDS), package: digest})
    return {**answer, "status": "ok" if done else "failed", "reasons": [], "startup_notes": result["startup_notes"]}


def deploy(req):
    """最後に成功したビルドを配備する。配備の受領証は、配備用の秘密を持つ工程だけが作れる。"""
    role_of(req, "developer")
    package = text_field(req.json_body(), "package", PACKAGE)
    digest = load(BUILDS).get(package)
    if digest is None:
        raise HttpError(409, "not_built_yet")
    status, result = fetch_json(f"{DEPLOY}/deploy", {"sha256": digest})
    if status != 200:
        raise HttpError(502, "deploy_failed")
    return {"package": package, "sha256": digest, "status": "deployed", "receipt": result["receipt"]}


if __name__ == "__main__":
    if not all(TOKENS.values()) or len(set(TOKENS.values())) != len(TOKENS):
        raise SystemExit("tokens must be non-empty and different from each other")
    if not LOCK.exists():
        save(LOCK, load(Path("lock.seed.json")))
    if not BUILDS.exists():
        save(BUILDS, {})
    serve({
        ("GET", "/ready"): ready,
        ("GET", "/api/me"): me,
        ("GET", "/api/lock"): show_lock,
        ("GET", "/api/releases"): show_releases,
        ("POST", "/api/proposals"): propose,
        ("POST", "/api/builds"): build,
        ("POST", "/api/deploys"): deploy,
    })
