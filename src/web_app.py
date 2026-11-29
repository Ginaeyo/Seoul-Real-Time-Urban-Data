"""배포 전에 내 컴퓨터에서 웹 대시보드를 미리 보는 서버.

GitHub Pages와 같은 화면(Dashboard.render_html)을 보여 준다. 표준 라이브러리만 사용한다.

실행:
    python src/web_app.py   (또는 python src/main.py --serve)
    → http://localhost:8000

경로:
    /           대시보드
    /data.json  화면에 쓰인 데이터
    /healthz    상태 확인용
"""

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from area_manager import AreaManager
from build_site import collect_records, load_previous, saved_records
from dashboard import FAILURE_NOTICE, Dashboard
from data_analyzer import DataAnalyzer
from seoul_api import SeoulAPI

KST = timezone(timedelta(hours=9))


class WebApp:
    """요청 경로를 받아 (상태 코드, Content-Type, 본문)을 돌려준다."""

    def __init__(self, area_manager=None, api=None, analyzer=None, dashboard=None,
                 cache_seconds=60, clock=time.time, saved_dir="site"):
        self.area_manager = area_manager or AreaManager()
        self.api = api or SeoulAPI()
        self.analyzer = analyzer or DataAnalyzer()
        self.dashboard = dashboard or Dashboard()
        self.cache_seconds = cache_seconds
        self.clock = clock
        self.saved_dir = saved_dir
        self._cache = None
        self._lock = threading.Lock()

    def snapshot(self):
        """(기록 목록, 생성 시각, 안내 문구). cache_seconds 동안 다시 조회하지 않는다."""
        now = self.clock()
        with self._lock:
            if self._cache and now - self._cache[0] < self.cache_seconds:
                return self._cache[1]
            saved = saved_records(load_previous(self.saved_dir)) if self.saved_dir else {}
            records = collect_records(self.area_manager, self.api, self.analyzer,
                                      self.dashboard, saved)
            generated_at = datetime.fromtimestamp(now, KST).isoformat(timespec="seconds")
            notice = FAILURE_NOTICE if any(r["source"] != "api" for r in records) else None
            self._cache = (now, (records, generated_at, notice))
            return self._cache[1]

    def handle(self, raw_path):
        path = urlparse(raw_path).path
        if path == "/healthz":
            return 200, "text/plain; charset=utf-8", b"ok"
        if path in ("/", "/index.html"):
            records, generated_at, notice = self.snapshot()
            body = self.dashboard.render_html(records, generated_at, notice=notice)
            return 200, "text/html; charset=utf-8", body.encode("utf-8")
        if path == "/data.json":
            records, generated_at, notice = self.snapshot()
            body = json.dumps({"generated_at": generated_at, "notice": notice, "areas": records},
                              ensure_ascii=False).encode("utf-8")
            return 200, "application/json; charset=utf-8", body
        body = "<!doctype html><meta charset='utf-8'><h1>404</h1><p><a href='/'>대시보드로</a></p>"
        return 404, "text/html; charset=utf-8", body.encode("utf-8")


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                status, content_type, body = app.handle(self.path)
            except Exception as error:  # 서버가 멈추지 않도록 안내만 한다.
                print(f"요청 처리 중 오류: {error}")
                status, content_type, body = (
                    500, "text/plain; charset=utf-8", "서버 오류가 발생했습니다.".encode("utf-8"))
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def run(host=None, port=None):
    host = host or os.getenv("HOST", "127.0.0.1")
    port = int(port or os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), make_handler(WebApp()))
    print(f"미리보기 실행 중: http://localhost:{port}  (종료: Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n서버를 종료합니다.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
