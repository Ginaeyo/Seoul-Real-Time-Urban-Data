"""미리보기 서버(WebApp) 경로 처리 확인 (실제 API·네트워크 호출 없음)."""

import json
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from dashboard import FAILURE_NOTICE  # noqa: E402
from place import Place  # noqa: E402
from urban_data import UrbanData  # noqa: E402
from web_app import WebApp  # noqa: E402


class FakeAreaManager:
    areas = [Place("강남역"), Place("명동 관광특구")]


class FakeAPI:
    def __init__(self, source="api"):
        self.source = source
        self.calls = []

    def get_data(self, place):
        self.calls.append(place.area_name)
        suffix = " (샘플)" if self.source == "sample" else ""
        return UrbanData(area_name=place.area_name, congestion="붐빔" + suffix,
                         weather="10°C", data_source=self.source)


class FakeAnalyzer:
    def analyze_congestion(self, congestion):
        return f"분석: {congestion}"


def make_app(source="api"):
    clock = types.SimpleNamespace(now=1000.0)
    app = WebApp(area_manager=FakeAreaManager(), api=FakeAPI(source), analyzer=FakeAnalyzer(),
                 cache_seconds=60, clock=lambda: clock.now, saved_dir=None)
    return app, clock


def test_index_renders_all_areas():
    app, _ = make_app()
    status, ctype, body = app.handle("/")
    page = body.decode("utf-8")
    assert status == 200 and ctype.startswith("text/html")
    assert sorted(app.api.calls) == ["강남역", "명동 관광특구"]
    assert "분석: 붐빔" in page
    assert FAILURE_NOTICE not in page.split("dash-data")[0]


def test_failure_notice_on_sample():
    app, _ = make_app("sample")
    page = app.handle("/")[2].decode("utf-8")
    assert FAILURE_NOTICE in page


def test_data_json():
    app, _ = make_app()
    status, ctype, body = app.handle("/data.json")
    data = json.loads(body)
    assert status == 200 and ctype.startswith("application/json")
    assert data["areas"][0]["level"] == 4


def test_results_are_cached_for_a_while():
    app, clock = make_app()
    app.handle("/")
    app.handle("/data.json")
    assert len(app.api.calls) == 2
    clock.now += 61
    app.handle("/")
    assert len(app.api.calls) == 4


def test_healthz_and_404():
    app, _ = make_app()
    assert app.handle("/healthz")[0] == 200
    assert app.handle("/nope")[0] == 404
