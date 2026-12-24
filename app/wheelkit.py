"""配布物（wheel。中身は zip）を読む道具。導入工程と採用審査の両方が使う。"""
import hashlib
import io
import zipfile

# wheel の「<名前>-<版>.data/purelib/」と「…/platlib/」の中身は、site-packages の直下へ置かれる
DATA_SCHEMES = ("purelib", "platlib")


class BadWheel(ValueError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def module_name(package: str) -> str:
    return package.replace("-", "_")


def installed_path(name: str):
    """zip の中の名前を、site-packages から見た置き場所に直す。置かないものは None。"""
    parts = name.split("/")
    if name.startswith("/") or "\\" in name or any(p in ("", ".", "..") for p in parts):
        raise BadWheel(f"unsafe path: {name!r}")
    if parts[0].endswith(".data"):
        return "/".join(parts[2:]) if len(parts) > 2 and parts[1] in DATA_SCHEMES else None
    return name


def read_wheel(data: bytes) -> dict:
    """{zip の中の名前: 中身} を返す。"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [i.filename for i in z.infolist() if not i.is_dir()]
            if len(names) != len(set(names)):
                raise BadWheel("duplicated names")
            return {n: z.read(n) for n in names}
    except zipfile.BadZipFile as e:
        raise BadWheel(str(e)) from None


def installed_files(members: dict) -> dict:
    """{site-packages から見た置き場所: 中身} を返す。"""
    out = {}
    for name, body in members.items():
        path = installed_path(name)
        if path is not None:
            if path in out:
                raise BadWheel(f"two files for {path!r}")
            out[path] = body
    return out


def record_matches(members: dict) -> bool:
    """wheel に同梱された RECORD（ファイルの一覧とハッシュ）が、実際の中身と合っているか。"""
    records = [n for n in members if n.endswith(".dist-info/RECORD")]
    if len(records) != 1:
        return False
    listed = {}
    for line in members[records[0]].decode("utf-8", "replace").splitlines():
        name, _, digest = line.partition(",sha256=")
        listed[name] = digest
    return listed == {n: sha256(b) for n, b in members.items() if n != records[0]}
