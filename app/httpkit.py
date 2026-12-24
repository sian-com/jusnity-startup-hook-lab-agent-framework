"""標準ライブラリだけで書いた、小さな JSON サーバーとクライアント。"""
import json
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 4 * 1024 * 1024


class HttpError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status, self.detail = status, detail


def serve(routes, port=8000):
    """routes は {(メソッド, パス): 関数(要求) → JSON にできる値か bytes}。"""

    class Handler(BaseHTTPRequestHandler):
        def _answer(self, status, value):
            raw = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode("utf-8")
            kind = "application/octet-stream" if isinstance(value, bytes) else "application/json; charset=utf-8"
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _handle(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    raise HttpError(413, "too_large")
                self.raw_body = self.rfile.read(length)
                path, _, self.query = self.path.partition("?")
                route = routes.get((self.command, path))
                if route is None:
                    raise HttpError(404, "not_found")
                self._answer(200, route(self))
            except HttpError as e:
                self._answer(e.status, {"detail": e.detail})
            except Exception as e:  # noqa: BLE001
                print(f"unexpected error: {type(e).__name__}: {e}", flush=True)
                self._answer(500, {"detail": "internal_error"})

        do_GET = do_POST = _handle

        def json_body(self):
            try:
                body = json.loads(self.raw_body)
            except ValueError:
                body = None
            if not isinstance(body, dict):
                raise HttpError(422, "json_object_required")
            return body

        def log_message(self, *args):  # 要求の中身を標準出力に残さない
            pass

    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


def fetch(url, payload=None, timeout=40):
    """コンテナどうしの通信に使う。(ステータス, 本文の bytes) を返す。"""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except OSError as e:
        raise HttpError(502, f"upstream_unavailable: {type(e).__name__}") from None


def fetch_json(url, payload=None):
    status, raw = fetch(url, payload)
    try:
        return status, json.loads(raw)
    except ValueError:
        raise HttpError(502, "upstream_invalid") from None
