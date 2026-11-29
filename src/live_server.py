"""로컬에서 버튼으로 서울시 API를 다시 조회하는 개발용 HTTP 서버.

PowerShell: python src/live_server.py
브라우저: http://127.0.0.1:8000
이 서버는 로컬 개발 전용이며 공개 배포용 인증/과금 제한을 갖추지 않았습니다.
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from main import ROOT, create_app

SITE = ROOT / "site"
_LOCK = threading.Lock()


def rebuild():
    key = os.getenv("SEOUL_API_KEY", "").strip()
    if not key:
        raise RuntimeError("SEOUL_API_KEY가 설정되지 않았습니다. 실시간 API 인증키가 필요합니다.")
    app = create_app(api_key=key, out_dir=SITE,
                     template=ROOT / "web" / "index.html",
                     previous=SITE / "data.json")
    snapshot = app.build()
    return {"generated_at": snapshot.generated_at,
            "sources": {name: sum(r["source"] == name for r in snapshot.records)
                        for name in ("api", "saved", "sample", "unavailable")}}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self.respond(200, b"ok", "text/plain; charset=utf-8")
        target = SITE / ("index.html" if path in ("/", "/index.html") else "data.json" if path == "/data.json" else "__not_found__")
        if not target.is_file():
            return self.respond(404, b"not found", "text/plain; charset=utf-8")
        ctype = "application/json" if target.name.endswith(".json") else "text/html"
        self.respond(200, target.read_bytes(), ctype + "; charset=utf-8")

    def do_POST(self):
        if urlsplit(self.path).path != "/refresh":
            return self.respond(404, b"not found", "text/plain; charset=utf-8")
        if not _LOCK.acquire(blocking=False):
            return self.respond(409, json.dumps({"error": "이미 갱신 중입니다."}).encode(), "application/json")
        try:
            result = rebuild()
            self.respond(200, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        except Exception as exc:
            message = str(exc) if isinstance(exc, RuntimeError) else "갱신 처리 중 오류가 발생했습니다. 서버 로그를 확인하세요."
            print("refresh error", type(exc).__name__, message)
            self.respond(500, json.dumps({"error": message}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        finally:
            _LOCK.release()


def main():
    if not (SITE / "index.html").exists():
        print("첫 실행: 기존 화면 파일을 생성합니다.")
        if os.getenv("SEOUL_API_KEY", "").strip():
            rebuild()
        else:
            raise SystemExit("API 키 설정 후 python src/main.py로 먼저 화면을 생성하세요.")
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("로컬 갱신 서버: http://127.0.0.1:8000 (종료 Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
