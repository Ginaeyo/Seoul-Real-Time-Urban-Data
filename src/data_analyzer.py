"""혼잡도를 분석하고 표현 형식과 독립적인 결과를 반환합니다."""
import math
from congestion_levels import (
    COMPARABLE_SOURCES, MIXED_SOURCES, normalize_congestion, normalize_traffic,
    FIRST_MORE, SECOND_MORE, EQUAL, UNKNOWN,
)


class DataAnalyzer:
    def analyze_congestion(self, congestion):
        """혼잡도 단계(1~4) 또는 알 수 없는 경우 None을 반환합니다."""
        return normalize_congestion(congestion)[0]

    def traffic_level(self, traffic):
        """도로 교통 단계(원활 1, 서행 2, 정체 3) 또는 알 수 없는 경우 None을 반환합니다."""
        return normalize_traffic(traffic)[0]

    def compare_congestion(self, area1, congestion1, area2, congestion2):
        """두 지역의 비교 상태를 반환합니다. 지역명 인자는 기존 호출 호환성을 위해 유지합니다."""
        level1 = self.analyze_congestion(congestion1)
        level2 = self.analyze_congestion(congestion2)
        if level1 is None or level2 is None:
            return UNKNOWN
        if level1 > level2:
            return FIRST_MORE
        if level1 < level2:
            return SECOND_MORE
        return EQUAL

    def calculate_population_midpoint(self, urban_data):
        """유효한 인구 범위의 정수 중간값을 반환합니다."""
        low = getattr(urban_data, "population_min", None)
        high = getattr(urban_data, "population_max", None)
        if type(low) is int and type(high) is int and 0 <= low <= high:
            return (low + high) // 2
        return None

    def source_status(self, first_data, second_data):
        """두 데이터의 출처를 비교할 수 있으면 None, 아니면 UNKNOWN 또는 MIXED_SOURCES를 반환합니다."""
        first_group = COMPARABLE_SOURCES.get(first_data.data_source)
        second_group = COMPARABLE_SOURCES.get(second_data.data_source)
        if first_group is None or second_group is None:
            return UNKNOWN
        if first_group != second_group:
            return MIXED_SOURCES
        return None

    def compare_urban_data(self, first_data, second_data):
        """출처 그룹이 같을 때만 혼잡도를 비교합니다."""
        status = self.source_status(first_data, second_data)
        if status is not None:
            return status
        return self.compare_congestion(first_data.area_name, first_data.congestion,
                                       second_data.area_name, second_data.congestion)

    def calculate_average_temperature(self, first_data, second_data):
        """출처 그룹이 같은 유효한 숫자형 기온 두 개의 산술평균을 반환합니다."""
        if self.source_status(first_data, second_data) is not None:
            return None
        temps = (first_data.weather, second_data.weather)
        if not all(type(t) in (int, float) and math.isfinite(t) for t in temps):
            return None
        return sum(temps) / 2
