"""build_site 흐름 확인 (실제 API·네트워크 호출 없음)."""

import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import build_site  # noqa: E402
from dashboard import FAILURE_NOTICE  # noqa: E402
from place import Place  # noqa: E402
from sample_data_provider import SampleDataProvider  # noqa: E402
from urban_data import UrbanData  # noqa: E402

KST = timezone(timedelta(hours=9))


class FakeAreaManager:
    areas = [Place("강남역"), Place("명동 관광특구")]


class FakeAPI:
    """live에 있는 지역은 실시간 값, 나머지는 샘플을 돌려준다."""

    def __init__(self, live):
        self.live = live
        self.calls = []

    def get_data(self, place):
        self.calls.append(place.area_name)
        if place.area_name in self.live:
            return UrbanData(area_name=place.area_name, congestion=self.live[place.area_name],
                             weather="10°C", data_source="api")
        return SampleDataProvider().get_data(place)


class FakeAnalyzer:
    def analyze_congestion(self, congestion):
        return f"분석: {congestion}"


def run(tmp_path, live, minute=0):
    api = FakeAPI(live)
    build_site.build(
        out_dir=str(tmp_path), site_url=None,
        area_manager=FakeAreaManager(), api=api, analyzer=FakeAnalyzer(),
        now=datetime(2026, 11, 28, 9, minute, tzinfo=KST),
    )
    data = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    return api, data


def test_all_live_has_no_notice(tmp_path):
    api, data = run(tmp_path, {"강남역": "붐빔", "명동 관광특구": "여유"})
    assert sorted(api.calls) == ["강남역", "명동 관광특구"]
    assert [a["area"] for a in data["areas"]] == ["강남역", "명동 관광특구"]
    assert [a["source"] for a in data["areas"]] == ["api", "api"]
    assert data["areas"][0]["analysis"] == "분석: 붐빔"
    assert data["notice"] is None
    assert FAILURE_NOTICE not in (tmp_path / "index.html").read_text(encoding="utf-8").split("dash-data")[0]


def test_failure_uses_sample_and_shows_notice(tmp_path):
    _, data = run(tmp_path, {"강남역": "붐빔"})
    assert data["areas"][1]["source"] == "sample"
    assert data["notice"] == FAILURE_NOTICE
    assert FAILURE_NOTICE in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_failure_reuses_last_successful_value(tmp_path):
    run(tmp_path, {"강남역": "붐빔", "명동 관광특구": "여유"}, minute=0)
    _, data = run(tmp_path, {}, minute=30)
    assert [a["source"] for a in data["areas"]] == ["saved", "saved"]
    assert data["areas"][1]["congestion"] == "여유"
    assert data["notice"] == FAILURE_NOTICE
    # 저장된 값은 다음 실패 때도 계속 쓰인다.
    _, data = run(tmp_path, {}, minute=59)
    assert data["areas"][0]["source"] == "saved"


def test_api_exception_does_not_stop_build(tmp_path):
    class BrokenAPI(FakeAPI):
        def get_data(self, place):
            if place.area_name == "강남역":
                raise RuntimeError("boom")
            return super().get_data(place)

    records = build_site.collect_records(
        FakeAreaManager(), BrokenAPI({"명동 관광특구": "보통"}), FakeAnalyzer(), build_site.Dashboard())
    assert [r["source"] for r in records] == ["missing", "api"]


def test_history_keeps_live_values_and_is_limited(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "HISTORY_LIMIT", 2)
    for minute in (0, 30, 59):
        _, data = run(tmp_path, {"강남역": "보통"}, minute)
    times = [h["t"] for h in data["history"]]
    assert times == ["2026-11-28T09:30:00+09:00", "2026-11-28T09:59:00+09:00"]
    assert list(data["history"][-1]["values"]) == ["강남역"]


def test_merge_history_ignores_broken_entries():
    snap = {"t": "2026-11-05T10:00:00+09:00", "values": {}}
    prev = {"history": [None, {"t": 1}, {"t": "2026-11-05T09:00:00+09:00", "values": {}}]}
    merged = build_site.merge_history(prev, snap)
    assert [h["t"] for h in merged] == ["2026-11-05T09:00:00+09:00", snap["t"]]
