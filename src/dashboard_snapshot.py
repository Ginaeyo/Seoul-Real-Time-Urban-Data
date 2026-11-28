"""한 번의 빌드에서 만들어진 대시보드 데이터 전체를 담는 데이터 모델.

출력 방식(HTML, JSON 등)과 무관하게 같은 형식으로 렌더러에 전달한다.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class DashboardSnapshot:
    generated_at: str          # 빌드 시각 (서울 기준, "YYYY-MM-DD HH:MM")
    notice: str | None         # 화면 상단 안내 문구, 안내할 내용이 없으면 None
    records: tuple             # 지역별 record(dict) 묶음

    def to_dict(self):
        return {
            "generated_at": self.generated_at,
            "notice": self.notice,
            "records": [dict(record) for record in self.records],
        }
