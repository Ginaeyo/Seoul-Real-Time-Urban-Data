"""서울 내 조회 지역의 이름과 API 코드를 담는 데이터 모델.

Place는 값을 저장하고 보여 주는 일만 한다(단일 책임).
- area_name: 조회할 지역명 (예: "강남역")
- area_code: 서울시 API에서 확인된 지역 코드. 확인되지 않았으면 None으로 둔다.
  확인되지 않은 코드를 임의로 만들지 않는다.
"""


class Place:
    def __init__(self, area_name, area_code=None):
        self.area_name = area_name  # 지역명
        self.area_code = area_code  # 확인된 API 코드, 없으면 None

    def get_info(self):
        """지역명과 코드를 {"name", "code"} 딕셔너리로 반환한다."""
        return {
            "name": self.area_name,
            "code": self.area_code
        }

    def __str__(self):
        return f"{self.area_name} ({self.area_code or '코드 없음'})"
