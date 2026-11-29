"""서울 실시간 도시데이터를 조회해 웹 대시보드(site/)를 만드는 빌드 진입점.

MainApp은 협력 객체를 모두 주입받아 실행 흐름만 조정한다.
  지역 목록(AreaManager) → 데이터 조회(DataProvider) → record 변환(RecordBuilder)
  → 스냅샷 → 출력(DashboardRenderer 목록)
객체 생성과 연결은 이 파일 아래쪽의 create_app()에서만 한다.
"""
import argparse
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Protocol

from area_manager import AreaManager
from data_analyzer import DataAnalyzer
from data_provider import DataProvider
from html_renderer import HtmlDashboardRenderer
from json_renderer import JsonDataRenderer
from record_builder import RecordBuilder
from sample_data_provider import SampleDataProvider
from saved_data_provider import SavedDataProvider
from dashboard_snapshot import DashboardSnapshot
from place import Place
from seoul_api import SeoulAPI
from unavailable_data_provider import UnavailableDataProvider

ROOT = Path(__file__).resolve().parents[1]
SEOUL_TZ = timezone(timedelta(hours=9), "KST")  # 한국은 서머타임이 없어 고정 오프셋을 쓴다.


class AreaSource(Protocol):
    """MainApp이 지역 목록에서 필요로 하는 기능만 정의한다(인터페이스 분리)."""

    def get_areas(self) -> list[Place]: ...


class SnapshotBuilder(Protocol):
    """MainApp이 record 변환에서 필요로 하는 기능만 정의한다."""

    def build(self, place: Place, urban_data) -> dict: ...

    def build_snapshot(self, records: list, generated_at: str) -> DashboardSnapshot: ...


class MainApp:
    """실행 흐름만 조정한다. 구체 클래스가 아닌 추상(DataProvider, DashboardRenderer 등)에 의존한다."""

    def __init__(self, provider: DataProvider, *, area_manager: AreaSource,
                 record_builder: SnapshotBuilder, renderers, clock: Callable[[], datetime]):
        self.provider = provider
        self.area_manager = area_manager
        self.record_builder = record_builder
        self.renderers = list(renderers)
        self.clock = clock
        self.outputs = []
        self.fallback_reasons = Counter()

    def build(self):
        """전 지역을 조회해 스냅샷을 만들고, 모든 렌더러로 출력한 뒤 스냅샷을 반환한다."""
        records = []
        self.fallback_reasons.clear()
        for place in self.area_manager.get_areas():
            urban_data = self.provider.get_data(place)
            if urban_data.fallback_reason:
                self.fallback_reasons[urban_data.fallback_reason] += 1
            records.append(self.record_builder.build(place, urban_data))
        generated_at = self.clock().strftime("%Y-%m-%d %H:%M")
        snapshot = self.record_builder.build_snapshot(records, generated_at)
        self.outputs = [renderer.render(snapshot) for renderer in self.renderers]
        return snapshot


def create_provider(api_key, previous_path):
    """키가 있으면 배포용(실시간 → 직전 저장값 → 정보 없음), 없으면 로컬 시연용(샘플) 공급자를 만든다."""
    if api_key:
        saved = SavedDataProvider(previous_path, fallback_provider=UnavailableDataProvider())
        return SeoulAPI(api_key, fallback_provider=saved)
    return SeoulAPI("", fallback_provider=SampleDataProvider())


def create_app(*, api_key, out_dir, template, previous):
    return MainApp(
        create_provider(api_key, previous),
        area_manager=AreaManager(),
        record_builder=RecordBuilder(DataAnalyzer()),
        renderers=[HtmlDashboardRenderer(template, out_dir), JsonDataRenderer(out_dir)],
        clock=lambda: datetime.now(SEOUL_TZ),
    )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="서울 실시간 도시데이터 웹 대시보드를 생성합니다.")
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="결과를 저장할 폴더 (기본: site)")
    parser.add_argument("--template", type=Path, default=ROOT / "web" / "index.html", help="HTML 템플릿 경로")
    parser.add_argument("--previous", type=Path, default=None,
                        help="직전 data.json 경로 (기본: <out>/data.json, 없으면 무시)")
    args = parser.parse_args(argv)
    if args.previous is None:
        args.previous = args.out / JsonDataRenderer.FILE_NAME
    return args


def main(argv=None):
    args = parse_args(argv)
    api_key = os.getenv("SEOUL_API_KEY", "").strip()
    app = create_app(api_key=api_key, out_dir=args.out, template=args.template, previous=args.previous)
    snapshot = app.build()

    sources = Counter(record["source"] for record in snapshot.records)
    print(f"지역 {len(snapshot.records)}곳 생성 ({snapshot.generated_at}): "
          + ", ".join(f"{source} {count}" for source, count in sorted(sources.items())))
    if app.fallback_reasons:
        print("대체 사유: " + ", ".join(f"{reason} {count}" for reason, count in sorted(app.fallback_reasons.items())))
    for path in app.outputs:
        print(f"저장: {path}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
