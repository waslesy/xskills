from __future__ import annotations

import argparse
import json
import mimetypes
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from src.counter import TokenizerCounter
from src.registry import public_registry


ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
COUNTER = TokenizerCounter(ROOT, allow_download=False)


class Handler(BaseHTTPRequestHandler):
    server_version = "TokenizerHub/0.1"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def json_response(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.headers.get('Origin') == 'null':
            self.send_header('Access-Control-Allow-Origin', 'null')
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 2_000_000:
            raise ValueError("输入内容过大。")
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            return self.json_response({"status": "ok"})
        if path == "/api/registry":
            return self.json_response(public_registry())
        self.serve_file(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            if path != "/api/count":
                return self.json_response({"error": "接口不存在。"}, 404)
            body = self.read_json()
            text = body.get("text")
            if not isinstance(text, str):
                raise ValueError("text 必须是字符串。")
            results = [asdict(item) for item in COUNTER.count_featured(text)]
            self.json_response({"text_length": len(text), "results": results})
        except (ValueError, json.JSONDecodeError) as exc:
            self.json_response({"error": str(exc)}, 400)
        except Exception as exc:
            self.json_response({"error": f"计数失败：{exc}"}, 500)

    def do_OPTIONS(self):
        if self.headers.get("Origin") != "null":
            return self.send_error(HTTPStatus.FORBIDDEN)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "null")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def serve_file(self, requested: str) -> None:
        if requested == "/":
            requested = "/index.html"
        if requested == "/TokenizerHub.html":
            data = (ROOT / "TokenizerHub.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if requested.startswith("/vendor/"):
            base, relative = ROOT / "vendor", requested.removeprefix("/vendor/")
        elif requested.startswith("/logo/"):
            base, relative = ROOT / "logo", requested.removeprefix("/logo/")
        else:
            base, relative = WEB, requested.lstrip("/")
        target = (base / unquote(relative)).resolve()
        if base.resolve() not in target.parents and target != base.resolve():
            return self.send_error(HTTPStatus.FORBIDDEN)
        if not target.is_file():
            return self.send_error(HTTPStatus.NOT_FOUND)
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    parser = argparse.ArgumentParser(description="本地多模型 Tokenizer 对比工具")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8766, type=int)
    parser.add_argument("--prepare", action="store_true", help="下载并缓存注册表中的 tokenizer")
    parser.add_argument("--offline", action="store_true", help="只使用现有本地缓存")
    args = parser.parse_args()

    global COUNTER
    COUNTER = TokenizerCounter(ROOT, allow_download=False)
    if args.prepare:
        for tokenizer_id in TokenizerCounter(ROOT, allow_download=True).prepare():
            print(f"已准备：{tokenizer_id}")
        return

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Tokenizer Hub 已启动：http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
