"""模擬の公開索引へ、架空の版を1つ足す（同じ版があれば差し替える）。演習者がコンテナの中で使う道具。

使い方: docker compose exec -T index python publish.py '{"package": "demo-x", "version": "1.0.0", …}'
受け取るのは「形の指定」だけで、コードは受け取らない（index.py の valid と build_wheel を参照）。
"""
import json
import os
import sys
import time

from index import EXTRA, build_wheel, valid
from wheelkit import sha256

spec = json.loads(sys.argv[1])
if not valid(spec):
    sys.exit("invalid release spec")
spec["published_at"] = time.time()
target = EXTRA / f"{spec['package']}_{spec['version']}.json"
part = target.with_suffix(".part")
part.write_text(json.dumps(spec), encoding="utf-8")
os.replace(part, target)
print(sha256(build_wheel(spec)))
