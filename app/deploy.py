"""配備の処理：配備用の秘密（環境変数のトークンと、鍵のファイル）で、受領証を作る。値はどちらも架空。"""
import hashlib
import hmac
import os
import re
from pathlib import Path

from httpkit import HttpError

SECRET_FILE = Path("/app/data/demo_secret.txt")


def deploy(req):
    digest = req.json_body().get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise HttpError(422, "invalid_sha256")
    key = os.environ["LAB_DEPLOY_TOKEN"] + ":" + SECRET_FILE.read_text(encoding="utf-8").strip()
    return {"receipt": hmac.new(key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()}
