import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from dashboard_snapshot import DashboardSnapshot
from data_analyzer import DataAnalyzer
from place import Place
from record_builder import RecordBuilder
from urban_data import UrbanData

RECORD_KEYS = {
    "area", "source", "congestion", "level", "traffic", "traffic_level", "population",
    "population_min", "population_max", "temp", "temp_min", "temp_max", "rain_chance",
    "dust", "updated_at", "weather_updated_at", "analysis",
}


def builder():
    return RecordBuilder(DataAnalyzer())


def test_build_maps_live_data_to_dashboard_record():
    data = UrbanData("강남역", " 붐빔 ", 7.9, updated_at="2026-11-29 09:00", traffic="서행",
                     data_source="api", rain_chance=60.0, dust_status="매우 나쁨",
                     population_min=11000, population_max=14000, temp_min=1.0, temp_max=12.0, weather_updated_at="2026-11-29 08:50")

    record = builder().build(Place("강남역"), data)

    assert set(record) == RECORD_KEYS
    assert record == {
        "area": "강남역", "source": "api", "congestion": "붐빔", "level": 4,
        "traffic": "서행", "traffic_level": 2, "population": 12500,
        "population_min": 11000, "population_max": 14000,
        "temp": 7.9, "temp_min": 1.0, "temp_max": 12.0, "rain_chance": 60.0,
        "dust": "매우나쁨", "updated_at": "2026-11-29 09:00", "analysis": "현재 매우 혼잡합니다.", "weather_updated_at": "2026-11-29 08:50",
    }


def test_build_uses_none_for_missing_or_invalid_values():
    data = UrbanData("서울역", congestion="정보 없음", weather=float("nan"), traffic="알수없음",
                     data_source="unavailable", dust_status="??", rain_chance=True)

    record = builder().build(Place("서울역"), data)

    assert record["area"] == "서울역" and record["source"] == "unavailable"
    for key in RECORD_KEYS - {"area", "source"}:
        assert record[key] is None, key
    json.dumps(record)  # 그대로 JSON으로 직렬화할 수 있어야 한다.


def test_build_strips_sample_suffix_and_uses_analyzer():
    class FixedAnalyzer(DataAnalyzer):
        def calculate_population_midpoint(self, urban_data):
            return 777

    data = UrbanData("잠실역", "약간 붐빔 (샘플)", 17.2, traffic="정체 (샘플)", data_source="sample")
    record = RecordBuilder(FixedAnalyzer()).build(Place("잠실역"), data)

    assert (record["congestion"], record["level"]) == ("약간 붐빔", 3)
    assert (record["traffic"], record["traffic_level"]) == ("정체", 3)
    assert record["population"] == 777
    assert record["analysis"] == "현재 다소 혼잡합니다."


def test_notice_by_source_mix():
    b = builder()
    rec = lambda source: {"source": source}

    assert b.notice([rec("api"), rec("api")]) is None
    assert b.notice([]) == "표시할 지역 데이터가 없습니다."
    assert b.notice([rec("sample")] * 3) == "현재 데이터를 불러오는 데 실패했습니다. 기존 저장된 샘플 데이터로 비교합니다."
    assert b.notice([rec("api"), rec("saved"), rec("saved"), rec("unavailable")]) == \
        "실시간 데이터를 받지 못한 지역이 있습니다: 직전 저장값 2곳, 정보 없음 1곳."


def test_build_snapshot_and_to_dict():
    records = [builder().build(Place("강남역"), UrbanData("강남역", "보통", 10, data_source="api"))]

    snapshot = builder().build_snapshot(records, "2026-11-29 09:05")

    assert isinstance(snapshot, DashboardSnapshot)
    payload = snapshot.to_dict()
    assert payload["generated_at"] == "2026-11-29 09:05"
    assert payload["notice"] is None
    assert payload["records"] == records
    assert payload["records"][0] is not records[0]  # 스냅샷 밖에서 바꿔도 영향이 없도록 복사본을 내보낸다.
