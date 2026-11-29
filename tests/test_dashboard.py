"""Dashboard 웹 렌더링 확인 (API·네트워크 호출 없음)."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from dashboard import FAILURE_NOTICE, Dashboard  # noqa: E402
from place import Place  # noqa: E402
from sample_data_provider import SampleDataProvider  # noqa: E402
from urban_data import UrbanData  # noqa: E402


def live_data(**overrides):
    values = dict(
        area_name="강남역", congestion="약간 붐빔", weather="12.3°C",
        population="15,000 (범위 중간값)", population_min=14000, population_max=16000,
        temp_min=8.0, temp_max=14.0, updated_at="2026-11-28 19:00",
        traffic="서행", rain_chance=30, dust_status="매우 나쁨",
    )
    values.update(overrides)
    return UrbanData(**values)


def embedded(page):
    start = page.index('<script id="dash-data" type="application/json">')
    start = page.index(">", start) + 1
    return json.loads(page[start:page.index("</script>", start)])


def test_levels_use_one_to_four():
    level = Dashboard.congestion_level
    assert [level(x) for x in ("여유", "보통", "약간 붐빔", "붐빔")] == [1, 2, 3, 4]
    assert level("보통 (샘플)") == 2
    assert level("정보 없음") is None and level(None) is None
    assert Dashboard.traffic_level("정체") == 3 and Dashboard.traffic_level("소통원활") is None


def test_parsers():
    assert Dashboard.parse_temperature("-4.5°C") == -4.5
    assert Dashboard.parse_temperature(0) == 0.0
    assert Dashboard.parse_temperature("정보 없음") is None
    assert Dashboard.parse_population("12,345 (범위 중간값)") == 12345
    assert Dashboard.parse_population(None) is None
    assert Dashboard.clean_dust("매우 나쁨") == "매우나쁨"
    assert Dashboard.clean_dust("모름") is None


def test_live_record_has_every_item():
    rec = Dashboard().to_record(Place("강남역"), live_data(), "현재 다소 혼잡합니다.")
    assert rec == {
        "area": "강남역", "source": "api",
        "congestion": "약간 붐빔", "level": 3, "traffic": "서행", "traffic_level": 2,
        "population": 15000, "population_min": 14000, "population_max": 16000,
        "temp": 12.3, "temp_min": 8.0, "temp_max": 14.0, "rain_chance": 30.0,
        "dust": "매우나쁨", "updated_at": "2026-11-28 19:00", "analysis": "현재 다소 혼잡합니다.",
    }


def test_invalid_ranges_are_dropped():
    rec = Dashboard().to_record(Place("강남역"), live_data(
        population_min=10, population_max=5, temp_min=5, temp_max=1, rain_chance=150))
    assert rec["population_min"] is None and rec["temp_min"] is None
    assert rec["rain_chance"] is None


def test_sample_record_keeps_omitted_items_empty():
    data = SampleDataProvider().get_data(Place("강남역"))
    rec = Dashboard().to_record(Place("강남역"), data)
    assert rec["source"] == "sample"
    assert rec["congestion"] == "약간 붐빔" and rec["level"] == 3
    assert rec["population"] is None and rec["updated_at"] is None
    assert rec["temp_min"] is None


def test_missing_record():
    rec = Dashboard().to_record(Place("명동"), None)
    assert rec["source"] == "missing" and rec["level"] is None


def test_render_html_embeds_data_and_notice():
    dash = Dashboard()
    rec = dash.to_record(Place("강남역"), live_data())
    page = dash.render_html([rec], "2026-11-28T19:00:00+09:00", notice=FAILURE_NOTICE)
    assert page.startswith("<!doctype html>")
    assert FAILURE_NOTICE in page
    payload = embedded(page)
    assert payload["records"][0]["area"] == "강남역"
    assert payload["generated_at"] == "2026-11-28 19:00"


def test_render_html_without_notice():
    page = Dashboard().render_html([], None)
    assert FAILURE_NOTICE not in page.split('<script id="dash-data"')[0]


def test_render_html_escapes_script_breakout():
    dash = Dashboard()
    rec = dash.to_record(Place("</script><script>alert(1)</script>"), live_data())
    page = dash.render_html([rec])
    assert "</script><script>alert(1)" not in page
    assert embedded(page)["records"][0]["area"].startswith("</script>")


def test_snapshot_keeps_only_live_values():
    dash = Dashboard()
    live = dash.to_record(Place("강남역"), live_data())
    sample = dash.to_record(Place("명동"), SampleDataProvider().get_data(Place("명동")))
    snap = dash.snapshot([live, sample], "t")
    assert list(snap["values"]) == ["강남역"]


def test_write_site(tmp_path):
    dash = Dashboard()
    rec = dash.to_record(Place("강남역"), live_data())
    path = dash.write_site(str(tmp_path), [rec], [], "2026-11-28T19:00:00+09:00")
    assert os.path.basename(path) == "index.html"
    assert (tmp_path / ".nojekyll").exists()
    saved = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    assert saved["areas"][0]["area"] == "강남역" and saved["notice"] is None
