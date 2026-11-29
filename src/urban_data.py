"""API 또는 샘플에서 받은 도시 정보를 담는 데이터 모델."""

class UrbanData:
    def __init__(self, area_name=None, congestion=None, weather=None, population=None,
                 updated_at=None, traffic=None, traffic_sample=False, data_source="api",
                 rain_chance=None, dust_status=None, *, population_min=None,
                 population_max=None, fallback_reason=None, temp_min=None, temp_max=None, weather_updated_at=None):
        self.area_name = area_name
        self.congestion = congestion
        self.weather = weather
        self.temp_min = temp_min  # 오늘 최저기온(°C), 없으면 None
        self.temp_max = temp_max  # 오늘 최고기온(°C), 없으면 None
        self.population = population  # 기존 호출 호환용
        self.population_min = population_min
        self.population_max = population_max
        self.fallback_reason = fallback_reason
        self.updated_at = updated_at
        self.weather_updated_at = weather_updated_at  # WEATHER_TIME (인구 관측 시각과 구분)
        self.traffic = traffic
        self.traffic_sample = traffic_sample
        self.data_source = data_source
        self.rain_chance = rain_chance
        self.dust_status = dust_status

   
