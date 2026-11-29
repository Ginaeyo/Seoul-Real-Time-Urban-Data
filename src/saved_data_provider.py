"""직전 배포 때 저장한 대시보드 데이터(data.json)를 대체 공급원으로 쓰는 공급자.

- 생성할 때 data.json을 한 번 읽어 지역명별 record를 보관한다.
- 실시간 출처(api, saved)였던 record만 사용한다. 샘플이나 빈 값은 저장값으로 쓰지 않는다.
- 저장값이 없거나 파일을 읽을 수 없으면 주입받은 대체 공급자에게 넘긴다.
"""
import json
import math
from pathlib import Path

from congestion_levels import API, SAVED
from data_provider import DataProvider
from place import Place
from urban_data import UrbanData

MISSING = "정보 없음"


class SavedDataProvider(DataProvider):
    REUSABLE_SOURCES = (API, SAVED)

    def __init__(self, path, *, fallback_provider: DataProvider):
        self.fallback_provider = fallback_provider
        self.records = self._load(path)

    def get_data(self, place: Place) -> UrbanData:
        if not isinstance(place, Place):
            raise TypeError("place must be a Place object")
        record = self.records.get(place.area_name)
        if record is None:
            return self.fallback_provider.get_data(place)

        low, high = self._count(record.get("population_min")), self._count(record.get("population_max"))
        if low is None or high is None or low > high:
            low = high = None
        temp_min, temp_max = self._number(record.get("temp_min")), self._number(record.get("temp_max"))
        if temp_min is not None and temp_max is not None and temp_min > temp_max:
            temp_min = temp_max = None
        rain_chance = self._number(record.get("rain_chance"))
        if rain_chance is not None and not 0 <= rain_chance <= 100:
            rain_chance = None

        return UrbanData(
            area_name=place.area_name,
            congestion=self._text(record.get("congestion")),
            weather=self._number(record.get("temp")),
            temp_min=temp_min,
            temp_max=temp_max,
            population_min=low,
            population_max=high,
            updated_at=self._text(record.get("updated_at")),
            weather_updated_at=self._text(record.get("weather_updated_at")),
            traffic=self._text(record.get("traffic")),
            data_source=SAVED,
            rain_chance=rain_chance,
            dust_status=self._text(record.get("dust")),
        )

    @classmethod
    def _load(cls, path):
        """data.json의 records를 {지역명: record}로 반환한다. 읽을 수 없으면 빈 dict."""
        if path is None:
            return {}
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        records = payload.get("records") if isinstance(payload, dict) else None
        if not isinstance(records, list):
            return {}
        return {
            record["area"]: record
            for record in records
            if isinstance(record, dict)
            and isinstance(record.get("area"), str)
            and record.get("source") in cls.REUSABLE_SOURCES
        }

    @staticmethod
    def _text(value):
        if not isinstance(value, str):
            return None
        value = value.strip()
        return value if value and value != MISSING else None

    @staticmethod
    def _number(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return float(value) if math.isfinite(value) else None

    @staticmethod
    def _count(value):
        return value if type(value) is int and value >= 0 else None
