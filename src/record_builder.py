"""Place와 UrbanData를 웹 대시보드가 읽는 record 형식으로 바꾸는 모듈.

- 계산(혼잡도·교통 단계, 인구 중간값)은 주입받은 DataAnalyzer에 맡긴다.
- 이 모듈은 값 정리와 화면 문구(분석 문장, 상단 안내) 만들기만 담당한다.
- 값이 없으면 None을 넣고, 화면에서 '정보 없음'으로 표시하게 한다.
"""
import math
from collections import Counter

from congestion_levels import API, SAVED, SAMPLE, UNAVAILABLE, normalize_congestion, normalize_traffic
from dashboard_snapshot import DashboardSnapshot

DUST_LABELS = {"좋음": "좋음", "보통": "보통", "나쁨": "나쁨", "매우나쁨": "매우나쁨", "매우 나쁨": "매우나쁨"}


class RecordBuilder:
    ANALYSIS_MESSAGES = {
        1: "현재 여유로운 상태입니다.",
        2: "현재 보통 수준입니다.",
        3: "현재 다소 혼잡합니다.",
        4: "현재 매우 혼잡합니다.",
    }

    def __init__(self, analyzer):
        self.analyzer = analyzer

    def build(self, place, urban_data):
        """지역 하나의 record(dict)를 반환한다."""
        level = self.analyzer.analyze_congestion(urban_data.congestion)
        traffic_level = self.analyzer.traffic_level(urban_data.traffic)
        return {
            "area": place.area_name,
            "source": urban_data.data_source,
            "congestion": normalize_congestion(urban_data.congestion)[1] if level else None,
            "level": level,
            "traffic": normalize_traffic(urban_data.traffic)[1] if traffic_level else None,
            "traffic_level": traffic_level,
            "population": self.analyzer.calculate_population_midpoint(urban_data),
            "population_min": urban_data.population_min,
            "population_max": urban_data.population_max,
            "temp": self._number(urban_data.weather),
            "temp_min": self._number(urban_data.temp_min),
            "temp_max": self._number(urban_data.temp_max),
            "rain_chance": self._number(urban_data.rain_chance),
            "dust": DUST_LABELS.get(urban_data.dust_status),
            "updated_at": str(urban_data.updated_at) if urban_data.updated_at else None,
            "analysis": self.ANALYSIS_MESSAGES.get(level),
        }

    def build_snapshot(self, records, generated_at):
        """record 목록과 빌드 시각으로 DashboardSnapshot을 만든다."""
        return DashboardSnapshot(generated_at=generated_at, notice=self.notice(records),
                                 records=tuple(records))

    def notice(self, records):
        """출처 집계로 상단 안내 문구를 만든다. 모두 실시간 값이면 None."""
        counts = Counter(record["source"] for record in records)
        total = sum(counts.values())
        if total == 0:
            return "표시할 지역 데이터가 없습니다."
        if counts[API] == total:
            return None
        if counts[SAMPLE] == total:
            return "실시간 데이터를 받지 못해 시연용 샘플 데이터로 표시합니다."
        parts = [f"{label} {counts[source]}곳" for source, label in
                 ((SAVED, "직전 저장값"), (SAMPLE, "샘플"), (UNAVAILABLE, "정보 없음")) if counts[source]]
        others = total - counts[API] - counts[SAVED] - counts[SAMPLE] - counts[UNAVAILABLE]
        if others:
            parts.append(f"기타 {others}곳")
        return "실시간 데이터를 받지 못한 지역이 있습니다: " +", ".join(parts) + "."

    @staticmethod
    def _number(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return value if math.isfinite(value) else None
