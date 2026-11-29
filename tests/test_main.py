"""API 또는 네트워크 없이 MainApp의 빌드 흐름을 확인합니다."""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from data_analyzer import DataAnalyzer
from data_provider import DataProvider
from main import MainApp, create_provider, main
from place import Place
from record_builder import RecordBuilder
from renderer import DashboardRenderer
from saved_data_provider import SavedDataProvider
from seoul_api import SeoulAPI
from urban_data import UrbanData

TEMPLATE = Path(__file__).resolve().parents[1] / "web" / "index.html"


class FakeAreaManager:
    def get_areas(self):
        return [Place("강남역"), Place("서울역")]


class FakeProvider(DataProvider):
    def __init__(self):
        self.received = []

    def get_data(self, place):
        self.received.append(place.area_name)
        if place.area_name == "서울역":
            return UrbanData(place.area_name, data_source="unavailable", fallback_reason="request_failed")
        return UrbanData(place.area_name, "붐빔", 7.9, data_source="api",
                         population_min=100, population_max=200)


class FakeRenderer(DashboardRenderer):
    def __init__(self, name):
        self.name = name
        self.received = None

    def render(self, snapshot):
        self.received = snapshot
        return self.name


def make_app(renderers):
    return MainApp(FakeProvider(), area_manager=FakeAreaManager(),
                   record_builder=RecordBuilder(DataAnalyzer()), renderers=renderers,
                   clock=lambda: datetime(2026, 11, 29, 9, 5))


def test_build_queries_every_area_and_sends_one_snapshot_to_all_renderers():
    html, data = FakeRenderer("index.html"), FakeRenderer("data.json")
    app = make_app([html, data])

    snapshot = app.build()

    assert app.provider.received == ["강남역", "서울역"]
    assert html.received is snapshot and data.received is snapshot
    assert app.outputs == ["index.html", "data.json"]
    assert snapshot.generated_at == "2026-11-29 09:05"
    first, second = snapshot.records
    assert (first["area"], first["level"], first["population"]) == ("강남역", 4, 150)
    assert (second["area"], second["source"], second["congestion"]) == ("서울역", "unavailable", None)
    assert snapshot.notice == "실시간 데이터를 받지 못한 지역이 있습니다: 정보 없음 1곳."
    assert app.fallback_reasons == {"request_failed": 1}


def test_build_works_without_renderers():
    """OCP: 렌더러 구성과 무관하게 MainApp 코드는 같다."""
    snapshot = make_app([]).build()
    assert len(snapshot.records) == 2


def test_create_provider_wires_chain_by_api_key(tmp_path):
    deploy = create_provider("test-key", tmp_path / "data.json")
    local = create_provider("", tmp_path / "data.json")

    assert isinstance(deploy, SeoulAPI) and isinstance(deploy.fallback_provider, SavedDataProvider)
    assert local.get_data(Place("강남역")).data_source == "sample"


def test_main_builds_site_without_api_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SEOUL_API_KEY", raising=False)
    out = tmp_path / "site"

    assert main(["--out", str(out), "--template", str(TEMPLATE)]) == 0

    payload = json.loads((out / "data.json").read_text(encoding="utf-8"))
    assert len(payload["records"]) == 121
    assert {record["source"] for record in payload["records"]} == {"sample"}
    assert (out / "index.html").exists()
    output = capsys.readouterr().out
    assert "지역 121곳 생성" in output and "missing_api_key 121" in output
