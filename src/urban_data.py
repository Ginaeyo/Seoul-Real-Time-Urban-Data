"""API 또는 샘플에서 받은 도시 정보를 담는 데이터 모델.

값을 보관하는 일만 한다. 값을 가져오는 일은 DataProvider,
가공은 RecordBuilder, 출력은 DashboardRenderer가 맡는다(단일 책임).
값이 없으면 None을 쓴다.
"""
from congestion_levels import API


class UrbanData:
    def __init__(self, area_name=None, congestion=None, weather=None, population=None,
                 updated_at=None, traffic=None, traffic_sample=False, data_source=API,
                 rain_chance=None, dust_status=None, *, population_min=None,
                 population_max=None, fallback_reason=None, temp_min=None, temp_max=None, weather_updated_at=None):
        self.area_name = area_name  # 지역명
        self.congestion = congestion  # 인구 혼잡도: 여유/보통/약간 붐빔/붐빔
        self.weather = weather  # 현재 기온(°C)
        self.temp_min = temp_min  # 오늘 최저기온(°C), 없으면 None
        self.temp_max = temp_max  # 오늘 최고기온(°C), 없으면 None
        self.population = population  # 기존 호출 호환용
        self.population_min = population_min  # 추정 인구 하한
        self.population_max = population_max  # 추정 인구 상한
        self.fallback_reason = fallback_reason  # 대체 데이터를 쓴 사유, 실시간이면 None
        self.updated_at = updated_at  # 데이터 기준 시각
        self.weather_updated_at = weather_updated_at
        self.traffic = traffic  # 교통 소통: 원활/서행/정체
        self.traffic_sample = traffic_sample  # 교통 값이 샘플인지 여부
        self.data_source = data_source  # 출처: api/saved/sample/unavailable
        self.rain_chance = rain_chance  # 강수확률(%)
        self.dust_status = dust_status  # 미세먼지 상태