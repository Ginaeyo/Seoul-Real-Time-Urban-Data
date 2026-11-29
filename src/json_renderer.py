"""스냅샷을 data.json으로 저장하는 렌더러.

다음 빌드에서 SavedDataProvider가 이 파일을 직전 저장값으로 읽는다.
"""
import json
from pathlib import Path

from renderer import DashboardRenderer


class JsonDataRenderer(DashboardRenderer):
    FILE_NAME = "data.json"

    def __init__(self, out_dir):
        self.out_dir = Path(out_dir)

    def render(self, snapshot) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path = self.out_dir / self.FILE_NAME
        path.write_text(json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        return path
