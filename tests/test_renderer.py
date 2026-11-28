import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from dashboard_snapshot import DashboardSnapshot
from html_renderer import HtmlDashboardRenderer
from json_renderer import JsonDataRenderer
from renderer import DashboardRenderer

TEMPLATE = Path(__file__).resolve().parents[1] / "web" / "index.html"
DATA_BLOCK = re.compile(r'<script id="dash-data" type="application/json">(.*?)</script>', re.S)


def snapshot(area="강남역"):
    return DashboardSnapshot("2026-11-29 09:05", None, ({"area": area, "source": "api", "level": 2},))


def test_renderer_is_abstract_and_implemented_by_both():
    with pytest.raises(TypeError):
        DashboardRenderer()
    assert issubclass(HtmlDashboardRenderer, DashboardRenderer)
    assert issubclass(JsonDataRenderer, DashboardRenderer)


def test_json_renderer_writes_data_json(tmp_path):
    path = JsonDataRenderer(tmp_path / "site").render(snapshot())

    assert path == tmp_path / "site" / "data.json"
    assert json.loads(path.read_text(encoding="utf-8")) == snapshot().to_dict()


def test_html_renderer_injects_snapshot_into_real_template(tmp_path):
    path = HtmlDashboardRenderer(TEMPLATE, tmp_path).render(snapshot())

    html = path.read_text(encoding="utf-8")
    blocks = DATA_BLOCK.findall(html)
    assert path.name == "index.html"
    assert len(blocks) == 1
    assert json.loads(blocks[0]) == snapshot().to_dict()
    # 템플릿 원본은 바뀌지 않는다.
    assert json.loads(DATA_BLOCK.search(TEMPLATE.read_text(encoding="utf-8")).group(1))["records"] == []


def test_html_renderer_escapes_closing_tags(tmp_path):
    path = HtmlDashboardRenderer(TEMPLATE, tmp_path).render(snapshot("</script><b>x</b>"))

    html = path.read_text(encoding="utf-8")
    block = DATA_BLOCK.search(html).group(1)
    assert "</script>" not in block
    assert json.loads(block)["records"][0]["area"] == "</script><b>x</b>"


def test_html_renderer_requires_one_data_block(tmp_path):
    template = tmp_path / "bad.html"
    template.write_text("<html><body>no data block</body></html>", encoding="utf-8")

    with pytest.raises(ValueError):
        HtmlDashboardRenderer(template, tmp_path / "out").render(snapshot())
