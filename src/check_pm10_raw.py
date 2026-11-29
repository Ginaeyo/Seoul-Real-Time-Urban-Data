
"""단일 지역의 도시데이터 API 원본 PM10 지표/PM10 농도 및 관측 시각 비교.
프로젝트 루트에서: python src/check_pm10_raw.py "홍대입구역(2호선)"
원본 JSON 전체/인증키는 저장하거나 출력하지 않습니다.
"""
import os
import sys
from urllib.parse import quote
import requests
from area_manager import AreaManager

def first_dict(value):
    if isinstance(value, list):
        return value[0] if value and isinstance(value[0], dict) else {}
    return value if isinstance(value, dict) else {}

def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "홍대입구역(2호선)"
    place = AreaManager().get_area(name)
    if place is None:
        raise SystemExit("등록되지 않은 지역입니다: " + name)
    key = os.getenv("SEOUL_API_KEY", "").strip()
    if not key:
        raise SystemExit("SEOUL_API_KEY 환경변수를 먼저 설정하세요.")
    identifier = str(place.area_code or place.area_name)
    url = ("http://openapi.seoul.go.kr:8088/" + quote(key, safe="")
           + "/json/citydata/1/5/" + quote(identifier, safe=""))
    try:
        response = requests.get(url, timeout=(3, 8))
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        raise SystemExit("API 요청 실패. 인증키와 네트워크를 확인하세요.")
    city = first_dict(payload.get("CITYDATA", {})) if isinstance(payload, dict) else {}
    weather = first_dict(city.get("WEATHER_STTS"))
    print("지역:", place.area_name)
    print("기상 관측 시각:", weather.get("WEATHER_TIME", "미수신"))
    for field, label in [("PM10_INDEX", "미세먼지(PM10) 등급"), ("PM10", "미세먼지(PM10) 농도"),
                         ("PM25_INDEX", "초미세먼지(PM2.5) 등급"), ("AIR_IDX", "통합대기환경지수")]:
        print(label + " [" + field + "]:", repr(weather.get(field)))
    print("참고: 서울시 사이트와 같은 지역·같은 관측 시각·같은 지표로 비교하세요.")

if __name__ == "__main__":
    main()
