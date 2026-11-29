"""웹 템플릿의 dash-data 블록에 스냅샷 JSON을 넣어 index.html로 저장하는 렌더러.

파일 하나로 열리므로 file://로 열어도, GitHub Pages에 올려도 같은 화면이 보인다.
"""
import json
import re
from pathlib import Path

from renderer import DashboardRenderer

DATA_BLOCK = re.compile(
    r'(<script id="dash-data" type="application/json">)(.*?)(</script>)', re.S)


class HtmlDashboardRenderer(DashboardRenderer):
    FILE_NAME = "index.html"

    def __init__(self, template_path, out_dir):
        self.template_path = Path(template_path)
        self.out_dir = Path(out_dir)

    def render(self, snapshot) -> Path:
        template = self.template_path.read_text(encoding="utf-8")
        if len(DATA_BLOCK.findall(template)) != 1:
            raise ValueError("템플릿에 dash-data 블록이 정확히 하나 있어야 합니다.")
        # 값 안의 "</script>" 등이 태그를 닫지 않도록 "</"를 이스케이프한다.
        payload = json.dumps(snapshot.to_dict(), ensure_ascii=False).replace("</", "<\\/")
        html = DATA_BLOCK.sub(lambda m: m.group(1) + payload + m.group(3), template)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path = self.out_dir / self.FILE_NAME
        path.write_text(html, encoding="utf-8")
        return path
