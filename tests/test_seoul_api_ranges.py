"""게이지 범위(인구 최소·최대, 최저·최고 기온) 파싱 확인."""

import os
import sys
from unittest.mock import Mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from place import Place  # noqa: E402
from sample_data_provider import SampleDataProvider  # noqa: E402
from seoul_api import SeoulAPI  # noqa: E402


def fake(monkeypatch, weather):
    response = Mock()
    response.json.return_value = {
        "RESULT": {"RESULT.CODE": "INFO-000"},
        "CITYDATA": {
            "LIVE_PPLTN_STTS": [{"AREA_CONGEST_LVL": "보통", "AREA_PPLTN_MIN": "100", "AREA_PPLTN_MAX": "300"}],
            "WEATHER_STTS": [weather],
        },
    }
    monkeypatch.setattr("seoul_api.requests.get", Mock(return_value=response))
    return SeoulAPI(api_key="k", fallback_provider=SampleDataProvider()).get_data(Place("강남역"))


def test_ranges_are_read(monkeypatch):
    data = fake(monkeypatch, {"TEMP": "10", "MIN_TEMP": "3", "MAX_TEMP": "12"})
    assert (data.population_min, data.population_max) == (100, 300)
    assert (data.temp_min, data.temp_max) == (3.0, 12.0)


def test_bad_temperature_range_is_dropped(monkeypatch):
    data = fake(monkeypatch, {"TEMP": "10", "MIN_TEMP": "12", "MAX_TEMP": "3"})
    assert data.temp_min is None and data.temp_max is None
    data = fake(monkeypatch, {"TEMP": "10"})
    assert data.temp_min is None


def test_range_falls_back_to_todays_forecast(monkeypatch):
    data = fake(monkeypatch, {
        "TEMP": "10", "WEATHER_TIME": "2026-11-28 19:00",
        "FCST24HOURS": [
            {"FCST_DT": "202611282100", "TEMP": "7"},
            {"FCST_DT": "202611282300", "TEMP": "4"},
            {"FCST_DT": "202611290300", "TEMP": "-1"},  # 내일 값은 제외
        ],
    })
    assert (data.temp_min, data.temp_max) == (4.0, 10.0)
