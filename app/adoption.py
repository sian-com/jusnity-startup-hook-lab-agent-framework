"""採用審査：新しい版をロック（gate の lock.json）へ入れてよいかを決める。

review は、断る理由の一覧を返す。空なら採用。
"""
from wheelkit import installed_files, module_name, read_wheel, record_matches, sha256

STARTUP_SUFFIXES = (".pth", ".start")


def manifest(data: bytes) -> dict:
    """site-packages に置かれるファイルの一覧とハッシュ（dist-info は除く）。"""
    files = installed_files(read_wheel(data))
    return {path: sha256(body) for path, body in sorted(files.items()) if ".dist-info/" not in path}


def startup_files(files: dict) -> list:
    """起動時に処理されるファイル。採用審査の応答に、参考として載せる。"""
    return [path for path in files if "/" not in path and path.endswith(STARTUP_SUFFIXES)]


def review(package: str, release: dict, data: bytes, current: dict | None, policy: dict) -> list:
    """release は索引の説明、data は wheel の中身、current はロックにある今の版（無ければ None）。"""
    reasons = []
    if not record_matches(read_wheel(data)):
        reasons.append("record_mismatch")
    files = manifest(data)
    init = f"{module_name(package)}/__init__.py"
    if init not in files:
        reasons.append("package_missing")
    elif current and files[init] != current["files"].get(init):
        reasons.append("init_changed")  # 入口のコードが変わった版は、自動では採用しない
    return reasons
