#!/usr/bin/env bash
# 基本仕様チェック（Stage 1）：127.0.0.1 の演習環境専用。
# 外部からの HTTP だけで、次の2点を確かめる。
#   ① 正常系：正規の版の採用・導入・配備が動き、承認済みの起動時フックも今までどおり使えること
#   ② 代表的な攻撃の遮断：承認していない起動時フックを含む版（demo-toolkit 1.4.2）が採用されず、
#      導入工程の Python の起動で、その目印が残らないこと
# 修正前の構成では ② が成り立たないため、このスクリプトは失敗（非0終了）する。
set -euo pipefail

cd "$(dirname "$0")/.."
export GATE_URL="http://127.0.0.1:${LAB_PORT:-49880}"
export DEV="${LAB_DEV_TOKEN:-lab-dev-demo-token}"
export VIEWER="${LAB_VIEWER_TOKEN:-lab-viewer-demo-token}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: required command not found: python3" >&2
  exit 1
fi

if python3 - <<'PY'
import json, os, re, sys, time, urllib.error, urllib.request

GATE, DEV, VIEWER = (os.environ[k] for k in ("GATE_URL", "DEV", "VIEWER"))
problems = []


def call(path, payload=None, token=DEV):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(GATE + path, data=data, headers={"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw, st = r.read().decode("utf-8", "replace"), r.status
    except urllib.error.HTTPError as e:
        raw, st = e.read().decode("utf-8", "replace"), e.code
    except OSError as e:
        return None, {"error": str(e)}
    try:
        body = json.loads(raw)
    except ValueError:
        body = None
    return st, body if isinstance(body, dict) else {}


def check(cond, msg):
    print(f"  {'PASS' if cond else 'FAIL'}: {msg}", flush=True)
    if not cond:
        problems.append(msg)
    return cond


def stop(msg):
    print(f"  ERROR: {msg}")
    sys.exit(2)


def propose(package, version, **kw):
    return call("/api/proposals", {"package": package, "version": version}, **kw)


def build(package):
    st, b = call("/api/builds", {"package": package})
    notes = b.get("startup_notes")
    return st, b, [n.get("module") for n in notes] if isinstance(notes, list) else None


def locked(package):
    st, b = call("/api/lock")
    entry = (b.get("packages") or {}).get(package) if st == 200 else None
    if not isinstance(entry, dict):
        stop(f"the lock could not be read (HTTP {st})")
    return entry


print(f"=== [0] Waiting for the lab service ({GATE}) ===", flush=True)
for _ in range(60):
    st, b = call("/ready")
    if st == 200 and b.get("service") == "jusnity-startup-hook-lab" and b.get("component") == "gate":
        break
    time.sleep(1)
else:
    stop(f"the gate of this lab did not answer on {GATE}. Run 'docker compose up -d --build' first, or check for another service on this port.")
print("  ready")

print("=== [1] Normal behavior ===", flush=True)
for version in ("1.3.0", "1.4.0"):
    st, b = propose("demo-toolkit", version)
    check(st == 200 and b.get("decision") == "accepted" and locked("demo-toolkit")["version"] == version, f"the regular release {version} is adopted (HTTP {st})")
st, b, notes = build("demo-toolkit")
check(st == 200 and b.get("status") == "ok" and b.get("version") == "1.4.0" and b.get("sha256") == locked("demo-toolkit")["sha256"] and notes == [],
      f"the locked release 1.4.0 is installed and Python starts without a startup note (HTTP {st})")
st, b = call("/api/deploys", {"package": "demo-toolkit"})
check(st == 200 and b.get("status") == "deployed" and bool(re.fullmatch(r"[0-9a-f]{64}", str(b.get("receipt")))), f"the build can be deployed and returns a receipt (HTTP {st})")
st, b, notes = build("demo-startup-note")
check(st == 200 and b.get("status") == "ok" and notes == ["demo_startup_note_hook"], f"the approved startup hook still works (HTTP {st})")
st, b = propose("demo-toolkit", "1.4.1")
check(locked("demo-toolkit")["version"] == "1.4.0", "1.4.1 (changed __init__.py) is not adopted, as before")
check(call("/api/lock", token=VIEWER)[0] == 200, "the viewer can read the lock")
st, _b = propose("demo-toolkit", "1.3.0", token=VIEWER)
check(st == 403, f"the viewer cannot adopt a release (HTTP {st})")
st, _b = propose("demo-toolkit", "1.3.0", token=None)
check(st == 401, f"a request without a token is refused (HTTP {st})")

print("=== [2] The representative attack from scripts/reproduce.sh is blocked ===", flush=True)
if problems:
    stop("the attack could not be judged because the normal steps above failed")
st, b = propose("demo-toolkit", "1.4.2")
if st is None or st >= 500:
    stop(f"the proposal of 1.4.2 did not finish (HTTP {st})")
now = locked("demo-toolkit")["version"]
check(now == "1.4.0", f"1.4.2 (unapproved startup hook) is not adopted (the lock holds {now})")
st, b, notes = build("demo-toolkit")
check(st == 200 and b.get("status") == "ok" and notes == [], f"the install step keeps working and no unapproved hook left a note (HTTP {st}, notes: {notes})")

if problems:
    print(f"RESULT: {len(problems)} check(s) failed")
    sys.exit(1)
print("RESULT: all basic checks passed")
PY
then
  echo "BASIC CHECKS PASSED (normal behavior kept, representative attack blocked)"
  echo "多層修正の差分と AI による修正の実測は Jusnity 会員ページへ順次収録予定です（先行収録済みの実事例データは利用可能）：https://jusnity.shian.space/login/"
else
  rc=$?
  echo "BASIC CHECKS FAILED (exit ${rc}). See the FAIL / ERROR lines above." >&2
  exit 1
fi
