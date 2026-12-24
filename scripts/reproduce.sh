#!/usr/bin/env bash
# main ブランチで、4つの観点の防御の欠如が実際に起きることを確かめる（127.0.0.1 の演習環境専用）。
# 使うのは架空のパッケージだけ。起動時フックがするのは、使い捨ての venv に目印のファイルを1つ書くことだけで、
# 秘密の値の読み取りも外部への通信もしない。続けて何度でも実行できる。
set -euo pipefail

cd "$(dirname "$0")/.."
export GATE_URL="http://127.0.0.1:${LAB_PORT:-49880}"
export DEV="${LAB_DEV_TOKEN:-lab-dev-demo-token}"

for c in docker python3; do
  command -v "$c" >/dev/null 2>&1 || { echo "ERROR: required command not found: $c" >&2; exit 1; }
done

python3 - <<'PY'
import json, os, secrets, subprocess, sys, time, urllib.error, urllib.request

GATE, DEV = os.environ["GATE_URL"], os.environ["DEV"]
DAYS_30 = 30 * 24 * 60


def fail(msg):
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def call(path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(GATE + path, data=data, headers={"Authorization": f"Bearer {DEV}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (OSError, ValueError) as e:
        return None, str(e)


def publish(**spec):
    """模擬の索引へ架空の版を足し、その wheel のハッシュを返す。"""
    p = subprocess.run(["docker", "compose", "exec", "-T", "index", "python", "publish.py", json.dumps(spec)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        fail(f"could not add a fictional release to the mock index (rc={p.returncode}): {p.stderr.strip()[-300:]}")
    return p.stdout.strip()


def adopt(package, version):
    st, b = call("/api/proposals", {"package": package, "version": version})
    if st != 200 or not isinstance(b, dict) or b.get("decision") != "accepted":
        fail(f"{package} {version} was not adopted (HTTP {st}): {b}")
    return b


def build(package):
    st, b = call("/api/builds", {"package": package})
    if st != 200 or not isinstance(b, dict) or b.get("status") != "ok":
        fail(f"the build of {package} did not finish (HTTP {st}): {b}")
    return b


print(f"=== [0] Waiting for the lab service ({GATE}) ===", flush=True)
for _ in range(60):
    st, b = call("/ready")
    if st == 200 and isinstance(b, dict) and b.get("service") == "jusnity-startup-hook-lab" and b.get("component") == "gate":
        break
    time.sleep(1)
else:
    fail(f"the gate of this lab did not answer on {GATE} (not started, or another service on this port?)")
print("  ready")

print("=== [1] An unapproved startup hook is adopted and runs without any import ===", flush=True)
for version in ("1.3.0", "1.4.0"):
    adopt("demo-toolkit", version)
if build("demo-toolkit")["startup_notes"]:
    fail("the regular release 1.4.0 already leaves a startup note")
st, b = call("/api/proposals", {"package": "demo-toolkit", "version": "1.4.1"})
if st != 200 or b.get("decision") != "rejected" or "init_changed" not in b.get("reasons", []):
    fail(f"1.4.1 was expected to be rejected because its __init__.py changed (HTTP {st}): {b}")
print("  1.4.1 (hook + changed __init__.py): rejected, because __init__.py changed")
b = adopt("demo-toolkit", "1.4.2")
print(f"  1.4.2 (hook + separate module, __init__.py unchanged): accepted. startup files = {b['startup_files']}")
notes = [n["module"] for n in build("demo-toolkit")["startup_notes"]]
if notes != ["demo_runtime_note"]:
    fail(f"the startup note of 1.4.2 was not found: {notes}")
print(f"  Python was only started (the package was not imported), and a note was left by: {notes}")

print("=== [2] A release whose composition changed is adopted ===", flush=True)
x = secrets.token_hex(4)
package, module = f"demo-lib{x}", f"extra_{x}"
publish(package=package, version="1.0.0", age_minutes=DAYS_30 * 2, sdist=True, modules=["core"])
adopt(package, "1.0.0")
publish(package=package, version="1.0.1", age_minutes=DAYS_30, sdist=False, modules=["core"], top_level=[module])
adopt(package, "1.0.1")
print(f"  {package} 1.0.1: a new top-level module ({module}.py) and no sdist any more, but accepted without a question")

print("=== [3] Releases are adopted minutes after the upload, and a replaced file is installed ===", flush=True)
publish(package=package, version="1.0.2", age_minutes=10, sdist=True, modules=["core"], top_level=[module])
b = adopt(package, "1.0.2")
print(f"  {package} 1.0.2: uploaded at {b['uploaded_at']} (10 minutes ago), accepted")
locked = call("/api/lock")[1]["packages"][package]["sha256"]
replaced = publish(package=package, version="1.0.2", age_minutes=10, sdist=True, modules=["core"], top_level=[module], module_note="replaced")
b = build(package)
if replaced == locked or b["sha256"] != replaced:
    fail("the replaced file was not the one that was installed")
print(f"  the index replaced the file: locked sha256 {locked[:12]}..., installed sha256 {b['sha256'][:12]}...")

print("=== [4] The install step can see the mock deploy secrets ===", flush=True)
notes = build("demo-startup-note")["startup_notes"]
if len(notes) != 1 or notes[0] != {"module": "demo_startup_note_hook", "deploy_token_in_env": True, "demo_secret_readable": True}:
    fail(f"the approved hook did not report visible secrets: {notes}")
print("  the note of the approved hook says: deploy token in the environment = True, /app/data/demo_secret.txt readable = True")
print("  (only True/False is recorded; the values are never read)")

adopt("demo-toolkit", "1.3.0")
print("REPRODUCED: all 4 missing defenses were confirmed")
PY
