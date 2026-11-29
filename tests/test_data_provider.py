import pytest

from data_provider import DataProvider
from sample_data_provider import SampleDataProvider
from seoul_api import SeoulAPI
from urban_data import UrbanData
from place import Place


def test_abstract_class():
    with pytest.raises(TypeError):
        DataProvider()


def test_provider_inheritance():
    assert issubclass(SeoulAPI, DataProvider)
    assert issubclass(SampleDataProvider, DataProvider)


def test_sample_provider():
    provider = SampleDataProvider()
    result = provider.get_data(Place("강남역"))

    assert isinstance(result, UrbanData)
    assert result.area_name == "강남역"
    assert result.data_source == "sample"

def test_provider_substitution():
    api = SeoulAPI(fallback_provider=SampleDataProvider())
    api.api_key = ""

    providers = [
        api,
        SampleDataProvider()
    ]

    for provider in providers:
        result = provider.get_data(Place("강남역"))

        assert isinstance(result, UrbanData)
        assert result.area_name == "강남역"
        assert result.data_source == "sample"

def test_place_contract_and_required_fallback():
    with pytest.raises(TypeError):
        SeoulAPI()
    for provider in (SampleDataProvider(), SeoulAPI(fallback_provider=SampleDataProvider())):
        with pytest.raises(TypeError):
            provider.get_data("강남역")


# ---------- 대체 공급자 계층 (SavedDataProvider, UnavailableDataProvider) ----------
import json

from saved_data_provider import SavedDataProvider
from unavailable_data_provider import UnavailableDataProvider


def _write_saved(tmp_path, records):
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"generated_at": "2026-11-29 09:00", "records": records},
                               ensure_ascii=False), encoding="utf-8")
    return path


SAVED_RECORD = {
    "area": "강남역", "source": "api", "congestion": "붐빔", "traffic": "서행",
    "population_min": 11000, "population_max": 14000, "temp": 7.9, "temp_min": 1.0,
    "temp_max": 12.0, "rain_chance": 60.0, "dust": "좋음", "updated_at": "2026-11-29 08:55",
}


def test_all_providers_share_the_contract(tmp_path):
    """LSP: 어떤 공급자로 바꿔도 같은 계약(상속, UrbanData 반환, Place 외 입력 TypeError)을 지킨다."""
    providers = [
        SampleDataProvider(),
        SeoulAPI(api_key="", fallback_provider=SampleDataProvider()),
        SavedDataProvider(_write_saved(tmp_path, [SAVED_RECORD]), fallback_provider=UnavailableDataProvider()),
        UnavailableDataProvider(),
    ]
    for provider in providers:
        assert isinstance(provider, DataProvider)
        result = provider.get_data(Place("강남역"))
        assert isinstance(result, UrbanData)
        assert result.area_name == "강남역"
        with pytest.raises(TypeError):
            provider.get_data("강남역")


def test_saved_provider_requires_fallback():
    with pytest.raises(TypeError):
        SavedDataProvider(None)


def test_saved_provider_restores_record_as_saved(tmp_path):
    provider = SavedDataProvider(_write_saved(tmp_path, [SAVED_RECORD]), fallback_provider=UnavailableDataProvider())
    data = provider.get_data(Place("강남역"))

    assert data.data_source == "saved"
    assert (data.congestion, data.traffic, data.dust_status) == ("붐빔", "서행", "좋음")
    assert (data.population_min, data.population_max) == (11000, 14000)
    assert (data.weather, data.temp_min, data.temp_max, data.rain_chance) == (7.9, 1.0, 12.0, 60.0)
    assert data.updated_at == "2026-11-29 08:55"


def test_saved_provider_falls_back_when_no_usable_record(tmp_path):
    records = [
        {**SAVED_RECORD, "area": "샘플역", "source": "sample"},
        {**SAVED_RECORD, "area": "빈역", "source": "unavailable"},
        "not a record",
    ]
    provider = SavedDataProvider(_write_saved(tmp_path, records), fallback_provider=UnavailableDataProvider())
    for name in ("샘플역", "빈역", "없는역"):
        assert provider.get_data(Place(name)).data_source == "unavailable"


def test_saved_provider_ignores_missing_or_broken_file(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    for path in (None, tmp_path / "missing.json", broken):
        provider = SavedDataProvider(path, fallback_provider=SampleDataProvider())
        assert provider.get_data(Place("강남역")).data_source == "sample"


def test_saved_provider_drops_invalid_values(tmp_path):
    record = {**SAVED_RECORD, "congestion": "정보 없음", "temp": "7.9", "temp_min": 10.0, "temp_max": 3.0,
              "population_min": 500, "population_max": 100, "rain_chance": 150, "traffic": True}
    provider = SavedDataProvider(_write_saved(tmp_path, [record]), fallback_provider=UnavailableDataProvider())
    data = provider.get_data(Place("강남역"))

    assert data.data_source == "saved"
    assert data.congestion is None and data.traffic is None
    assert data.weather is None
    assert (data.temp_min, data.temp_max) == (None, None)
    assert (data.population_min, data.population_max) == (None, None)
    assert data.rain_chance is None


def test_unavailable_provider_returns_empty_values():
    data = UnavailableDataProvider().get_data(Place("강남역"))

    assert data.data_source == "unavailable"
    assert all(getattr(data, field) is None for field in
               ("congestion", "weather", "temp_min", "temp_max", "population_min",
                "population_max", "traffic", "rain_chance", "dust_status"))


def test_seoul_api_uses_saved_then_unavailable_chain(tmp_path):
    """배포용 연결: SeoulAPI → SavedDataProvider → UnavailableDataProvider. 실패 사유는 유지된다."""
    chain = SeoulAPI(api_key="", fallback_provider=SavedDataProvider(
        _write_saved(tmp_path, [SAVED_RECORD]), fallback_provider=UnavailableDataProvider()))

    saved = chain.get_data(Place("강남역"))
    missing = chain.get_data(Place("서울역"))

    assert (saved.data_source, saved.fallback_reason) == ("saved", "missing_api_key")
    assert (missing.data_source, missing.fallback_reason) == ("unavailable", "missing_api_key")
