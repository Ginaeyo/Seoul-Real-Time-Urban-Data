"""대시보드 출력 방식의 공통 규칙을 정의하는 추상 클래스."""
from abc import ABC, abstractmethod
from pathlib import Path

from dashboard_snapshot import DashboardSnapshot


class DashboardRenderer(ABC):
    """DashboardSnapshot 하나를 받아 결과물을 저장하고 그 경로를 반환한다.

    새 출력 형식이 필요하면 이 클래스를 상속한 렌더러를 추가해 MainApp에 전달한다.
    MainApp은 바꾸지 않는다.
    """

    @abstractmethod
    def render(self, snapshot: DashboardSnapshot) -> Path:
        pass
