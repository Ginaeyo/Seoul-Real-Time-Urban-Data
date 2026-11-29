"""GitHub Pages에 배포할 웹 대시보드를 만드는 모듈.

담당: 원미혜 / 데이터 필드 협의: 민경환

- to_record(place, urban_data, analysis, source): 화면에 쓸 값으로 정리
- render_html(records, generated_at, notice=...): 대시보드 HTML 한 장
- write_site(out_dir, records, history, generated_at, notice=...): site/ 저장

표시 규칙
- 항목별 그래프: 인구혼잡도·도로 교통 → 도넛, 추정 인구·기온·강수확률 → 게이지,
  미세먼지 → 숫자 카드, 갱신 시각 → 텍스트
- source가 "api"(실시간) 또는 "saved"(마지막 성공 값)이면 값이 없는 항목은 '정보 없음'.
- source가 "sample"/"missing"이면 샘플에 없는 항목은 카드 자체를 그리지 않는다.
- 혼잡도 단계는 1(여유)~4(붐빔), 교통은 1(원활)~3(정체).

API 요청이나 데이터 분석은 이 모듈에서 수행하지 않는다. 표준 라이브러리만 사용한다.
"""

import html
import json
import math
import os
import re

MISSING = "정보 없음"
SAMPLE_SUFFIX = " (샘플)"
FAILURE_NOTICE = "현재 데이터를 불러오는 데 실패했습니다. 기존 저장된 샘플 데이터로 비교합니다."

CONGESTION_LEVELS = {"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4}
TRAFFIC_LEVELS = {"원활": 1, "서행": 2, "정체": 3}
DUST_LABELS = ("좋음", "보통", "나쁨", "매우나쁨")
SOURCES = ("api", "saved", "sample", "missing")


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


class Dashboard:
    """서울 실시간 도시데이터 웹 대시보드."""

    # ------------------------------------------------------------------
    # 값 정리
    # ------------------------------------------------------------------
    @staticmethod
    def clean_congestion(congestion):
        """'약간 붐빔 (샘플)' → '약간 붐빔'. 4단계가 아니면 None."""
        if not isinstance(congestion, str):
            return None
        text = congestion.replace(SAMPLE_SUFFIX, "").strip()
        return text if text in CONGESTION_LEVELS else None

    @classmethod
    def congestion_level(cls, congestion):
        return CONGESTION_LEVELS.get(cls.clean_congestion(congestion))

    @staticmethod
    def traffic_level(traffic):
        return TRAFFIC_LEVELS.get(str(traffic or "").strip())

    @staticmethod
    def parse_temperature(weather):
        if isinstance(weather, (int, float)) and not isinstance(weather, bool):
            return _number(weather)
        match = re.fullmatch(r"\s*([+-]?\d+(?:\.\d+)?)\s*(?:°C)?\s*", str(weather or ""))
        return _number(match.group(1)) if match else None

    @staticmethod
    def parse_population(population):
        """'12,345 (범위 중간값)' → 12345."""
        if isinstance(population, int) and not isinstance(population, bool):
            return population
        raw = str(population or "").split(" ", 1)[0].replace(",", "")
        return int(raw) if raw.isdecimal() else None

    @staticmethod
    def clean_dust(dust):
        text = str(dust or "").replace(" ", "")
        return text if text in DUST_LABELS else None

    @staticmethod
    def detect_source(urban_data):
        if urban_data is None:
            return "missing"
        source = getattr(urban_data, "data_source", "api")
        congestion = getattr(urban_data, "congestion", None)
        if source == "sample" or (isinstance(congestion, str) and congestion.endswith(SAMPLE_SUFFIX)):
            return "sample"
        return "api"

    def to_record(self, place, urban_data, analysis=None, source=None):
        area = getattr(place, "area_name", None)
        if area is None and isinstance(place, str):
            area = place
        if area is None:
            area = getattr(urban_data, "area_name", None) or MISSING

        get = lambda name: getattr(urban_data, name, None)  # noqa: E731
        congestion = self.clean_congestion(get("congestion"))
        traffic = str(get("traffic") or "").strip() or None
        if traffic not in TRAFFIC_LEVELS:
            traffic = None
        rain = _number(get("rain_chance"))
        if rain is not None and not 0 <= rain <= 100:
            rain = None
        pop_min, pop_max = get("population_min"), get("population_max")
        if not (isinstance(pop_min, int) and isinstance(pop_max, int) and 0 <= pop_min <= pop_max):
            pop_min = pop_max = None
        temp_min, temp_max = _number(get("temp_min")), _number(get("temp_max"))
        if temp_min is None or temp_max is None or temp_min > temp_max:
            temp_min = temp_max = None
        updated = get("updated_at")

        return {
            "area": area,
            "source": source if source in SOURCES else self.detect_source(urban_data),
            "congestion": congestion,
            "level": CONGESTION_LEVELS.get(congestion),
            "traffic": traffic,
            "traffic_level": TRAFFIC_LEVELS.get(traffic),
            "population": self.parse_population(get("population")),
            "population_min": pop_min,
            "population_max": pop_max,
            "temp": self.parse_temperature(get("weather")),
            "temp_min": temp_min,
            "temp_max": temp_max,
            "rain_chance": rain,
            "dust": self.clean_dust(get("dust_status")),
            "updated_at": str(updated) if updated else None,
            "analysis": analysis or None,
        }

    @staticmethod
    def snapshot(records, generated_at):
        """추이 기록용 한 시점 값 (실시간 값만)."""
        return {
            "t": generated_at,
            "values": {
                r["area"]: {"level": r.get("level"), "temp": r.get("temp")}
                for r in records if r.get("source") == "api"
            },
        }

    # ------------------------------------------------------------------
    # HTML
    # ------------------------------------------------------------------
    @staticmethod
    def _format_time(value):
        if not value:
            return "-"
        match = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})", str(value))
        return f"{match.group(1)} {match.group(2)}" if match else str(value)

    def render_html(self, records, generated_at=None, *, notice=None):
        payload = {
            "generated_at": self._format_time(generated_at),
            "notice": notice,
            "records": list(records),
        }
        data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
        notice_html = ""
        if notice:
            notice_html = f'<div class="notice" role="alert">{html.escape(notice)}</div>'
        return (
            _PAGE.replace("__NOTICE__", notice_html)
            .replace("__UPDATED__", html.escape(self._format_time(generated_at)))
            .replace("__DATA__", data_json)
        )

    def write_site(self, out_dir, records, history, generated_at, notice=None):
        """index.html, data.json, .nojekyll 저장. index.html 경로를 반환한다."""
        os.makedirs(out_dir, exist_ok=True)
        data = {
            "generated_at": generated_at,
            "notice": notice,
            "areas": list(records),
            "history": list(history or []),
        }
        with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8"):
            pass
        path = os.path.join(out_dir, "index.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.render_html(records, generated_at, notice=notice))
        return path


# ----------------------------------------------------------------------
# HTML 템플릿: congestion_chart.py PNG의 배치(왼쪽 카드 3개 + 오른쪽 큰 패널)와
# 색을 웹으로 옮기고, 왼쪽 위 메뉴로 화면을 바꾼다. 기본 화면은 '전체 현황'.
# ----------------------------------------------------------------------
_PAGE = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>서울 실시간 도시데이터</title>
<style>
  :root {
    --bg: #f7f8fb; --ink: #172136; --muted: #646f81; --line: #d9dde6; --panel: #eef0f6;
    --track: #dfe3eb; --accent: #3d5afe; --side: 190px;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink);
         font: 14px/1.45 "Noto Sans KR", "Malgun Gothic", "Apple SD Gothic Neo", sans-serif; }
  svg text { font-family: inherit; }
  .layout { display: grid; grid-template-columns: var(--side) 1fr; min-height: 100vh;
            background: linear-gradient(to right, #fff calc(var(--side) - 1px), var(--line) calc(var(--side) - 1px), var(--line) var(--side), transparent var(--side)); }
  .sidebar { padding: 20px 12px; display: flex; flex-direction: column; gap: 4px;
             position: sticky; top: 0; height: 100vh; }
  .brand { font-weight: 700; font-size: 14px; margin: 0 8px 14px; color: var(--muted); }
  .menu { display: flex; flex-direction: column; gap: 4px; }
  .menu button { all: unset; cursor: pointer; padding: 10px 12px; border-radius: 10px;
                 color: var(--muted); font-weight: 500; display: flex; gap: 10px; align-items: center; }
  .menu button:hover { background: var(--panel); }
  .menu button[aria-current="page"] { background: var(--ink); color: #fff; }
  .menu svg { width: 18px; height: 18px; fill: currentColor; }
  .side-meta { font-size: 12px; color: var(--muted); margin: auto 8px 0; }
  main { padding: 18px 26px 18px; min-width: 0; }
  header.top { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px;
               margin-bottom: 12px; flex-wrap: wrap; }
  header.top h1 { margin: 0; font-size: 26px; line-height: 1.2; font-weight: 800; }
  header.top .sub { color: var(--muted); font-size: 16px; margin-top: 2px; }
  header.top .sub:empty { display: none; }
  .src { font-size: 13px; color: var(--muted); text-align: right; }
  .notice { background: #fff4e5; border: 1px solid #f5c58a; color: #8a4b00; border-radius: 10px;
            padding: 8px 14px; margin-bottom: 12px; font-weight: 500; }
  .picker { display: flex; gap: 22px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
  .picker label { font-size: 14px; color: var(--muted); display: flex; align-items: center; gap: 10px; }
  .picker input, .picker select { font: inherit; color: var(--ink); padding: 6px 12px; border: 1px solid var(--line);
                                  border-radius: 10px; background: #fff; min-width: 220px; }
  .picker input:focus, .picker select:focus { outline: 2px solid var(--accent); border-color: transparent; }
  #view { min-width: 0; }
  .grid { display: grid; grid-template-columns: minmax(260px, 1fr) minmax(0, 1.85fr); gap: 14px; }
  .grid.rev { grid-template-columns: minmax(0, 1.5fr) minmax(300px, 1fr); }
  .col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .card { background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 12px 16px;
          box-shadow: 0 4px 12px rgba(23,33,54,.05); min-width: 0; display: flex; flex-direction: column; }
  .card h3 { margin: 0 0 4px; font-size: 15px; font-weight: 500; display: flex; gap: 8px; align-items: center; }
  .split { display: flex; gap: 0; flex: 1 1 auto; min-height: 0; }
  .split > div { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; }
  .split > div + div { border-left: 1px solid var(--line); padding-left: 14px; }
  .split > div:first-child { padding-right: 14px; }
  .badge { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 999px;
           background: var(--panel); color: var(--muted); }
  .badge.saved { background: #e8f0fe; color: #1a4fb4; }
  .badge.sample { background: #fff4e5; color: #8a4b00; }
  .value { font-size: 24px; font-weight: 700; text-align: center; line-height: 1.2; }
  .value.small { font-size: 18px; }
  .value.left { text-align: left; }
  .muted { color: var(--muted); }
  .main-card { text-align: center; }
  .main-card .area { font-size: 20px; font-weight: 700; }
  .main-card .analysis { font-size: 15px; margin: 2px 0 8px; }
  .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
           display: flex; flex-direction: column; min-height: 0; }
  .panel + .panel { margin-top: 10px; }
  .pair { display: flex; gap: 12px; min-height: 0; }
  .pair > * { flex: 1; min-width: 0; }
  .scale { display: flex; gap: 5px; justify-content: center; margin: 4px auto 0; width: 100%; max-width: 300px; }
  .scale span { flex: 1; height: 7px; border-radius: 4px; opacity: .45; }
  .scale span.on { opacity: 1; }
  .scale-labels { display: flex; gap: 5px; width: 100%; max-width: 300px; margin: 2px auto 0;
                  font-size: 11px; color: var(--muted); }
  .scale-labels span { flex: 1; text-align: center; }
  .note { font-size: 12px; color: var(--muted); margin-top: 8px; }
  .note.right { text-align: right; }
  .updated { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 2px 12px; font-size: 12px; color: var(--muted); }
  .legend i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin-right: 4px; }
  .mini-title { font-size: 12px; color: var(--muted); text-align: center;
                white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fit { display: flex; flex-direction: column; justify-content: center; min-height: 0; }
  .fit > svg { display: block; width: 100%; height: auto; max-height: 260px; }
  .fit.side { flex-direction: row; align-items: center; gap: 14px; }
  .fit.side > svg { width: 60%; max-width: 340px; }
  .fit.side > .side-text { flex: 0 1 auto; min-width: 0; text-align: left; }
  .fit.side .value, .fit.side .mini-title { text-align: left; }
  .value.right { text-align: right; }
  .prows { display: flex; flex-direction: column; gap: 6px; min-height: 0; }
  .prow { display: flex; align-items: stretch; gap: 10px; min-height: 0; }
  .prow .pname { align-self: center; }
  .prow + .prow { border-top: 1px solid var(--line); padding-top: 6px; }
  .prow .pname { flex: 0 0 42%; min-width: 0; font-size: 13px; text-align: left;
                 white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .prow .pval { flex: 1 1 0; min-width: 0; min-height: 0; display: flex; flex-direction: column; justify-content: center; }
  .prow .pval .fit.side { justify-content: flex-end; }
  .pcols { display: flex; min-height: 0; }
  .pcol { flex: 1 1 0; min-width: 0; min-height: 0; display: flex; align-items: stretch; gap: 8px; padding: 0 10px; }
  .pcol:first-child { padding-left: 0; }
  .pcol:last-child { padding-right: 0; }
  .pcol + .pcol { border-left: 1px solid #c4c9d4; }
  .pcol .pname { flex: 0 0 auto; align-self: center; font-size: 13px; color: var(--muted);
                 white-space: normal; word-break: keep-all; line-height: 1.3; }
  .pcol .pval { flex: 1 1 0; min-width: 0; min-height: 0; display: flex; flex-direction: column; justify-content: center; }
  .pcol .fit.side { justify-content: flex-end; gap: 8px; }
  .pcol .value { white-space: nowrap; }
  @media (max-width: 1450px) {
    .grid.rev { grid-template-columns: minmax(0, 1.25fr) minmax(300px, 1fr); }
    .pcol { gap: 4px; padding: 0 6px; } .pcol .pname { font-size: 12px; max-width: 5.2em; }
    .pcol .value.small { font-size: 14px; }
  }
  .fit.donut-side { flex-direction: row; align-items: center; justify-content: center; gap: 18px; }
  .fit.donut-side > svg { width: 55%; max-width: 220px; }
  .legend.vlist { display: flex; flex-direction: column; flex-wrap: nowrap; align-items: flex-start; gap: 6px;
                  font-size: 13px; white-space: nowrap; }
  .legend.vlist i { width: 11px; height: 11px; border-radius: 50%; }
  .picker.nowrap { flex-wrap: nowrap; } .picker.nowrap > * { min-width: 0; flex: 0 1 240px; }
  .duo { display: flex; gap: 14px; min-height: 0; }
  .duo > .card { flex: 1 1 0; min-width: 0; }
  .legend.grid2 { display: grid; grid-template-columns: repeat(2, auto); justify-content: center; gap: 4px 18px;
                  font-size: 13px; margin-top: 4px; }
  .legend.grid2 i { width: 11px; height: 11px; border-radius: 50%; }
  .grid.ov { grid-template-columns: minmax(260px, 1fr) minmax(0, 2.5fr); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 7px 8px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
  th { color: var(--muted); font-weight: 500; font-size: 12px; position: sticky; top: 0; background: #fff; }
  tbody tr { cursor: pointer; } tbody tr:hover { background: var(--panel); }
  .table-wrap { max-height: 520px; overflow: auto; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .empty { color: var(--muted); padding: 24px 0; text-align: center; }
  .dust-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; text-align: center; }
  .dust-grid b { display: block; font-size: 22px; line-height: 1.2; }

  /* 데스크톱: 화면 크기와 상관없이 스크롤 없이 한 화면에 맞춘다 (표 안쪽 스크롤만 허용). */
  @media (min-width: 761px) {
    html, body { height: 100%; overflow: hidden; }
    .layout { height: 100vh; min-height: 0; }
    main { height: 100vh; display: flex; flex-direction: column; overflow: hidden; }
    #view { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; }
    .grid { flex: 1 1 0; min-height: 0; }
    .col { min-height: 0; }
    .col > .card { flex: 1 1 0; min-height: 0; }
    .col > .card.auto { flex: 0 0 auto; }
    .card > .fit, .panel > .fit, .split .fit, .pair .fit { flex: 1 1 0; }
    .fit > svg { flex: 1 1 0; min-height: 0; height: 100%; max-height: none; }
    .main-card .panel { flex: 1 1 0; }
    .main-card .panel.big { flex: 1.5 1 0; }
    .main-card .pair { flex: 1 1 0; }
    .pair .panel { margin-top: 0; }
    .pair > div > .panel + .panel { margin-top: 10px; }
    .card > .pair { flex: 1 1 0; min-height: 0; }
    .card.auto > .pair { flex: 0 0 auto; }
    .pair > div { display: flex; flex-direction: column; min-height: 0; }
    .table-wrap { flex: 1 1 0; min-height: 0; max-height: none; }
    .fit.side { justify-content: center; }
    .fit.side > svg { flex: 0 1 auto; width: auto; min-width: 0; height: 100%; max-width: 72%; }
    .card > .prows, .card > .pcols { flex: 1 1 0; }
    .card.auto > .pcols { flex: 0 0 auto; }
    .pcol .pval > .fit { flex: 1 1 0; }
    .fit.donut-side > svg { flex: 0 1 auto; width: auto; height: 100%; min-width: 0; max-width: 60%; }
    .prows > .prow { flex: 1 1 0; }
    .card.auto > .prows, .card.auto .prow { flex: 0 0 auto; }
    .prow .pval > .fit { flex: 1 1 0; }
    .col > .duo { flex: 1 1 0; }
    .duo > .card > .fit { flex: 1 1 0; }
  }
  @media (max-width: 1200px) { :root { --side: 150px; } .menu button { padding: 9px 10px; } }
  @media (min-width: 761px) and (max-width: 1000px) {
    .grid { grid-template-columns: minmax(200px, 1fr) minmax(0, 1.6fr); }
    .grid.rev { grid-template-columns: minmax(0, 1.6fr) minmax(200px, 1fr); }
  }
  /* 낮은 화면(노트북 배율 125~150% 등): 여백과 글자를 줄인다. */
  @media (min-width: 761px) and (max-height: 760px) {
    main { padding: 10px 18px; } header.top { margin-bottom: 6px; }
    header.top h1 { font-size: 20px; } header.top .sub { font-size: 13px; }
    .notice { padding: 4px 12px; margin-bottom: 6px; font-size: 13px; }
    .picker { margin-bottom: 6px; gap: 14px; } .picker input, .picker select { padding: 3px 10px; }
    .grid, .col { gap: 8px; } .card { padding: 6px 12px; border-radius: 12px; }
    .card h3 { font-size: 13px; margin-bottom: 0; }
    .value { font-size: 18px; } .value.small { font-size: 15px; }
    .main-card .area { font-size: 16px; } .main-card .analysis { font-size: 13px; margin: 0 0 4px; }
    .panel { padding: 4px 8px; } .panel + .panel, .pair > div > .panel + .panel { margin-top: 6px; }
    .note { margin-top: 2px; } .updated { margin-top: 1px; } .scale-labels, .legend, .mini-title { font-size: 11px; }
    .dust-grid b { font-size: 18px; } th, td { padding: 4px 8px; }
    .duo { gap: 8px; } .prows { gap: 3px; } .prow + .prow { padding-top: 3px; } .legend.grid2 { font-size: 11px; gap: 2px 12px; }
  }
  @media (max-width: 760px) {
    .layout { grid-template-columns: 1fr; background: none; }
    .grid, .grid.rev, .grid.ov { grid-template-columns: 1fr; }
    .pcols { flex-direction: column; gap: 8px; } .pcol { padding: 0; } .pcol + .pcol { border-left: 0; border-top: 1px solid #c4c9d4; padding-top: 8px; }
    .duo { flex-direction: column; }
    .sidebar { position: static; height: auto; flex-direction: row; flex-wrap: wrap; align-items: center;
               padding: 8px; background: #fff; border-bottom: 1px solid var(--line); }
    .brand, .side-meta { display: none; }
    .menu { flex-direction: row; }
    .menu button { white-space: nowrap; padding: 8px 10px; font-size: 14px; }
    .menu svg { display: none; }
    main { padding: 14px 12px; } header.top h1 { font-size: 22px; }
    .pair { flex-direction: column; }
    .picker input { min-width: 0; width: 100%; }
  }
</style>
</head>
<body>
<div class="layout">
  <nav class="sidebar" aria-label="메뉴">
    <div class="brand">서울 도시데이터</div>
    <div class="menu" id="menu">
      <button data-view="overview"><svg viewBox="0 0 24 24"><path d="M3 13h8V3H3zm0 8h8v-6H3zm10 0h8V11h-8zm0-18v6h8V3z"/></svg>전체 현황</button>
      <button data-view="area"><svg viewBox="0 0 24 24"><path d="M12 2a7 7 0 00-7 7c0 5.25 7 13 7 13s7-7.75 7-13a7 7 0 00-7-7zm0 9.5A2.5 2.5 0 1112 6a2.5 2.5 0 010 5.5z"/></svg>지역 상세</button>
      <button data-view="compare"><svg viewBox="0 0 24 24"><path d="M10 3H5a2 2 0 00-2 2v14a2 2 0 002 2h5zm4 0v18h5a2 2 0 002-2V5a2 2 0 00-2-2z"/></svg>두 지역 비교</button>
    </div>
    <div class="side-meta">갱신 시각 __UPDATED__</div>
  </nav>

  <main>
    <header class="top">
      <div>
        <h1 id="title">서울 실시간 도시데이터</h1>
        <div class="sub" id="subtitle"></div>
      </div>
      <div class="src">갱신 시각 __UPDATED__</div>
    </header>
    __NOTICE__
    <div id="view"></div>
  </main>
</div>

<script id="dash-data" type="application/json">__DATA__</script>
<script>
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("dash-data").textContent);
  var RECORDS = DATA.records || [];
  var BY_NAME = {};
  RECORDS.forEach(function (r) { BY_NAME[r.area] = r; });

  var CROWD = ["여유", "보통", "약간 붐빔", "붐빔"];
  var CROWD_ARC = ["#48cd90", "#f5c635", "#f18549", "#e6544e"];
  var CROWD_TEXT = ["#397455", "#8a6800", "#a74e1c", "#ac393c"];
  var TRAFFIC = ["원활", "서행", "정체"];
  var TRAFFIC_ARC = ["#48cd90", "#f5c635", "#e6544e"];
  var TRAFFIC_TEXT = ["#397455", "#8a6800", "#ac393c"];
  var DUST = ["좋음", "보통", "나쁨", "매우나쁨"];
  var MUTED = "#646f81", TRACK = "#dfe3eb", INK = "#172136";
  var SVGNS = "http://www.w3.org/2000/svg";
  var VIEWS = { overview: "전체 현황", area: "지역 상세", compare: "두 지역 비교" };

  var state = { view: "overview", area: null, a: null, b: null };

  // ---------- 공통 ----------
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function h(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html != null) n.innerHTML = html;
    return n;
  }
  function s(tag, attrs, parent) {
    var n = document.createElementNS(SVGNS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function t(parent, x, y, text, attrs) {
    var a = { x: x, y: y, "text-anchor": "middle", "font-size": 13, fill: MUTED };
    for (var k in (attrs || {})) a[k] = attrs[k];
    var n = s("text", a, parent);
    n.textContent = text;
    return n;
  }
  function svgBox(W, H, label) {
    return s("svg", { viewBox: "0 0 " + W + " " + H, preserveAspectRatio: "xMidYMid meet",
                      role: "img", "aria-label": label || "" });
  }
  function fit(children) {
    var f = h("div", "fit");
    children.forEach(function (c) { if (c) f.appendChild(c); });
    return f;
  }
  function trusted(r) { return r && (r.source === "api" || r.source === "saved"); }
  // 실시간/저장 값은 비어 있어도 카드를 그리고('정보 없음'), 샘플에 없는 항목은 카드를 그리지 않는다.
  function shown(r, value) { return value != null || trusted(r); }
  function badge(r) {
    if (!r) return "";
    if (r.source === "saved") return '<span class="badge saved">저장된 값</span>';
    if (r.source === "sample") return '<span class="badge sample">샘플</span>';
    if (r.source === "missing") return '<span class="badge sample">데이터 없음</span>';
    return "";
  }
  // 지역 목록 표에서는 저장된 값도 실시간이 아니므로 「샘플」로 표시한다.
  function tableBadge(r) { return r && r.source !== "api" ? '<span class="badge sample">샘플</span>' : ""; }
  function fmtTemp(v) { return v == null ? "정보 없음" : (Math.round(v * 10) / 10).toFixed(1) + "°C"; }
  function fmtPeople(v) { return v == null ? "정보 없음" : "약 " + v.toLocaleString("ko-KR") + "명"; }
  function fmtRain(v) { return v == null ? "정보 없음" : Math.round(v) + "%"; }
  function dustColor(d) { var i = DUST.indexOf(d); return i < 0 ? MUTED : CROWD_TEXT[i]; }
  function dustLabel(d) { return d === "매우나쁨" ? "매우 나쁨" : (d || "정보 없음"); }
  function arc(cx, cy, R, r, a0, a1) {
    var large = a1 - a0 > Math.PI ? 1 : 0;
    function p(rad, a) { return (cx + rad * Math.cos(a)).toFixed(2) + "," + (cy + rad * Math.sin(a)).toFixed(2); }
    return "M" + p(R, a0) + "A" + R + "," + R + " 0 " + large + " 1 " + p(R, a1) +
           "L" + p(r, a1) + "A" + r + "," + r + " 0 " + large + " 0 " + p(r, a0) + "Z";
  }

  // ---------- 반원 도넛: 단계 (현재 단계만 진하게, 아래 가운데 라벨) ----------
  function levelDonut(level, names, arcColors, textColors, caption) {
    var W = 300, H = 178, cx = 150, cy = 158, R = 136, r = 92;
    var label = level ? names[level - 1] : "정보 없음";
    var svg = svgBox(W, H, (caption || "") + " " + label);
    var n = names.length, gap = 0.025;
    for (var i = 0; i < n; i++) {
      var a0 = Math.PI + i * Math.PI / n + gap, a1 = Math.PI + (i + 1) * Math.PI / n - gap;
      var on = level === i + 1;
      s("path", { d: arc(cx, cy, on ? R + 8 : R, r, a0, a1), fill: level ? arcColors[i] : TRACK,
                  opacity: level ? (on ? 1 : 0.28) : 1 }, svg);
    }
    t(svg, cx, cy - (caption ? 26 : 8), label, { "font-size": label.length > 3 ? 30 : 36,
      "font-weight": 700, fill: level ? textColors[level - 1] : MUTED });
    if (caption) t(svg, cx, cy - 2, caption, { "font-size": 15 });
    return svg;
  }

  // ---------- 원형 도넛: 분포 (전체 현황) ----------
  function distributionDonut(counts, names, colors, unknown) {
    var W = 240, cx = W / 2, cy = W / 2, R = 112, r = 76;
    var svg = svgBox(W, W, "분포");
    var segs = counts.map(function (c, i) { return { name: names[i], value: c, color: colors[i] }; });
    if (unknown) segs.push({ name: "정보 없음", value: unknown, color: TRACK });
    var total = segs.reduce(function (a, x) { return a + x.value; }, 0);
    if (!total) { t(svg, cx, cy, "데이터 없음"); return fit([svg]); }
    var a = -Math.PI / 2;
    segs.forEach(function (x) {
      if (!x.value) return;
      var a1 = a + x.value / total * Math.PI * 2;
      if (x.value === total) s("circle", { cx: cx, cy: cy, r: (R + r) / 2, fill: "none", stroke: x.color, "stroke-width": R - r }, svg);
      else s("path", { d: arc(cx, cy, R, r, a, a1), fill: x.color, stroke: "#fff", "stroke-width": 2 }, svg);
      a = a1;
    });
    t(svg, cx, cy + 6, total + "곳", { "font-size": 30, "font-weight": 700, fill: INK });
    t(svg, cx, cy + 30, "조회 지역", { "font-size": 14 });
    var f = fit([svg, h("div", "legend vlist", segs.map(function (x) {
      return '<span><i style="background:' + x.color + '"></i>' + x.name + " " + x.value + "</span>";
    }).join(""))]);
    f.className = "fit donut-side";
    return f;
  }

  // ---------- 게이지 (반원) ----------
  function gauge(opt) {
    var W = 260, H = 150, cx = W / 2, cy = 124, R = 104, r = 78;
    var hasRange = opt.min != null && opt.max != null && opt.max > opt.min;
    var ok = hasRange && opt.value != null;
    var items = [];
    if (hasRange || opt.value == null) {
      var svg = svgBox(W, H, opt.label);
      s("path", { d: arc(cx, cy, R, r, Math.PI, 2 * Math.PI), fill: TRACK }, svg);
      if (ok) {
        var f = Math.max(0, Math.min(1, (opt.value - opt.min) / (opt.max - opt.min)));
        var a = Math.PI + f * Math.PI;
        if (f > 0.002) s("path", { d: arc(cx, cy, R, r, Math.PI, a), fill: opt.color }, svg);
        // 현재 값을 가리키는 화살표
        var ca = Math.cos(a), sa = Math.sin(a), tip = r - 4, base = tip - 20;
        s("line", { x1: cx, y1: cy, x2: cx + base * ca, y2: cy + base * sa,
                    stroke: "#3b4659", "stroke-width": 4, "stroke-linecap": "round" }, svg);
        s("polygon", { points: [
            (cx + tip * ca) + "," + (cy + tip * sa),
            (cx + base * ca - 9 * sa) + "," + (cy + base * sa + 9 * ca),
            (cx + base * ca + 9 * sa) + "," + (cy + base * sa - 9 * ca)].join(" "), fill: "#3b4659" }, svg);
        s("circle", { cx: cx, cy: cy, r: 6, fill: "#3b4659" }, svg);
        t(svg, cx - (R + r) / 2, cy + 22, opt.minLabel, { "font-size": 17 });
        t(svg, cx + (R + r) / 2, cy + 22, opt.maxLabel, { "font-size": 17 });
      }
      items.push(svg);
    }
    var v = h("div", "value" + (opt.small ? " small" : ""), esc(opt.text));
    if (opt.value == null) v.style.color = MUTED;
    var texts = [v];
    // 범위가 없으면(샘플 등) 빈 게이지 대신 숫자만 보여 준다.
    if (!hasRange && opt.value != null && opt.noRange) texts.push(h("div", "mini-title", esc(opt.noRange)));
    if (!opt.side) return fit(items.concat(texts));
    var side = h("div", "side-text");
    texts.forEach(function (n) { side.appendChild(n); });
    var f = fit(items.concat([side]));
    f.className = "fit side";
    return f;
  }
  // 추정 인구 게이지 기준: 0 ~ 전체 지역 중 가장 많은 추정 인구
  var POP_MAX = null;
  RECORDS.forEach(function (r) {
    if (r.population != null && (POP_MAX == null || r.population > POP_MAX)) POP_MAX = r.population;
  });
  function populationGauge(r, small, side) {
    return gauge({ value: r.population, min: 0, max: POP_MAX, color: "#5b7cfa",
      minLabel: "0", maxLabel: POP_MAX == null ? "" : POP_MAX.toLocaleString("ko-KR"),
      text: fmtPeople(r.population), label: "추정 인구", small: small, side: side });
  }
  function tempGauge(r, small, side) {
    return gauge({ value: r.temp, min: r.temp_min, max: r.temp_max, color: "#f18549",
      minLabel: r.temp_min == null ? "" : "최저 " + r.temp_min + "°", maxLabel: r.temp_max == null ? "" : "최고 " + r.temp_max + "°",
      text: fmtTemp(r.temp), label: "기온", small: small, side: side, noRange: "최저·최고 기온 정보 없음" });
  }
  function rainGauge(r, small, side) {
    return gauge({ value: r.rain_chance, min: 0, max: 100, color: "#4f8ff7", minLabel: "0%", maxLabel: "100%",
      text: fmtRain(r.rain_chance), label: "강수확률", small: small, side: side });
  }

  function card(title, body, r, cls) {
    var c = h("section", "card" + (cls ? " " + cls : ""));
    c.appendChild(h("h3", null, esc(title) + " " + badge(r)));
    if (body) c.appendChild(body);
    return c;
  }
  function dustValue(r, left) {
    var d = h("div", "value" + (left ? " left" : ""), esc(dustLabel(r.dust)));
    d.style.color = r.dust ? dustColor(r.dust) : MUTED;
    return d;
  }
  function scale(level) {
    var w = h("div");
    w.appendChild(h("div", "scale", CROWD_ARC.map(function (c, i) {
      return '<span class="' + (level === i + 1 ? "on" : "") + '" style="background:' + c + '"></span>';
    }).join("")));
    w.appendChild(h("div", "scale-labels", CROWD.map(function (n) { return "<span>" + n + "</span>"; }).join("")));
    return w;
  }
  function crowdPanel(r, cls, head) {
    var p = h("div", "panel" + (cls ? " " + cls : ""));
    if (head) p.appendChild(head);
    p.appendChild(fit([levelDonut(r.level, CROWD, CROWD_ARC, CROWD_TEXT, "인구혼잡도")]));
    p.appendChild(scale(r.level));
    return p;
  }

  // ---------- 지역 선택 ----------
  var datalist = h("datalist");
  datalist.id = "area-list";
  RECORDS.forEach(function (r) { var o = document.createElement("option"); o.value = r.area; datalist.appendChild(o); });
  document.body.appendChild(datalist);

  function areaPicker(label, key) {
    var l = h("label", null, "<span>" + esc(label) + "</span>");
    var input = h("input");
    input.setAttribute("list", "area-list");
    input.value = state[key] || "";
    input.placeholder = "지역명 검색";
    input.addEventListener("change", function () {
      if (BY_NAME[input.value]) { state[key] = input.value; renderView(); }
      else input.value = state[key] || "";
    });
    input.addEventListener("focus", function () { input.select(); });
    l.appendChild(input);
    return l;
  }

  // ---------- 화면: 지역 상세 ----------
  function viewArea(root) {
    var r = BY_NAME[state.area];
    var picker = h("div", "picker");
    picker.appendChild(areaPicker("지역", "area"));
    root.appendChild(picker);
    if (!r) { root.appendChild(h("div", "empty", "지역을 선택하세요.")); return; }

    var grid = h("div", "grid"), left = h("div", "col"), right = h("div", "col");
    if (shown(r, r.traffic)) {
      left.appendChild(card("도로 교통상황", fit([levelDonut(r.traffic_level, TRAFFIC, TRAFFIC_ARC, TRAFFIC_TEXT, "도로 소통")]), r));
    }
    var hasRain = shown(r, r.rain_chance), hasDust = shown(r, r.dust);
    if (hasRain || hasDust) {
      var env = h("section", "card"), split = h("div", "split");
      if (hasRain) { var a = h("div"); a.appendChild(h("h3", null, "강수확률 " + badge(r))); a.appendChild(rainGauge(r, true)); split.appendChild(a); }
      if (hasDust) { var b = h("div"); b.appendChild(h("h3", null, "미세먼지 " + badge(r))); b.appendChild(fit([dustValue(r, true)])); split.appendChild(b); }
      env.appendChild(split); left.appendChild(env);
    }
    if (shown(r, r.population)) left.appendChild(card("추정 인구", populationGauge(r, false, true), r));

    var main = h("section", "card main-card");
    main.appendChild(h("div", "area", esc(r.area) + " " + badge(r)));
    if (r.analysis) main.appendChild(h("div", "analysis", esc(r.analysis)));
    main.appendChild(crowdPanel(r, "big"));
    if (shown(r, r.temp)) {
      var tc = h("div", "panel");
      tc.appendChild(h("div", "muted", "기온"));
      tc.appendChild(tempGauge(r, false, true));
      main.appendChild(tc);
    }
    main.appendChild(h("div", "note", "인구혼잡도는 서울시 API의 4단계 분류입니다."));
    right.appendChild(main);

    grid.appendChild(left); grid.appendChild(right);
    root.appendChild(grid);
  }

  // ---------- 화면: 두 지역 비교 ----------
  function compareText(x, y) {
    if (trusted(x) !== trusted(y)) return "실시간 데이터와 샘플 데이터의 혼잡도 순위는 비교하지 않습니다.";
    if (!x.level || !y.level) return "혼잡도를 비교할 수 없습니다.";
    if (x.level > y.level) return x.area + "이(가) " + y.area + "보다 혼잡합니다.";
    if (x.level < y.level) return y.area + "이(가) " + x.area + "보다 혼잡합니다.";
    return "두 지역의 혼잡도는 같습니다.";
  }
  function pairCard(title, x, y, valueX, valueY, draw, cls) {
    var showX = shown(x, valueX), showY = shown(y, valueY);
    if (!showX && !showY) return null;
    var c = h("section", "card" + (cls ? " " + cls : ""));
    c.appendChild(h("h3", null, esc(title)));
    var rows = h("div", "pcols");
    // 두 칸의 지역명 너비를 같게 해서 그래프 크기를 맞춘다 (긴 이름은 줄바꿈).
    var nameWidth = Math.min(Math.max(x.area.length, y.area.length), 9) * 0.92 + "em";
    [[x, showX], [y, showY]].forEach(function (pair) {
      var row = h("div", "pcol");
      var nm = h("div", "pname", esc(pair[0].area) + " " + badge(pair[0]));
      nm.style.width = nameWidth;
      row.appendChild(nm);
      var val = h("div", "pval");
      val.appendChild(pair[1] ? draw(pair[0]) : h("div", "muted value small right", "샘플에 없는 항목"));
      row.appendChild(val);
      rows.appendChild(row);
    });
    c.appendChild(rows);
    return c;
  }
  function viewCompare(root) {
    var picker = h("div", "picker");
    picker.appendChild(areaPicker("첫 번째 지역", "a"));
    picker.appendChild(areaPicker("두 번째 지역", "b"));
    root.appendChild(picker);
    var x = BY_NAME[state.a], y = BY_NAME[state.b];
    if (!x || !y) { root.appendChild(h("div", "empty", "비교할 두 지역을 선택하세요.")); return; }
    if (x.area === y.area) { root.appendChild(h("div", "empty", "서로 다른 두 지역을 선택해주세요.")); return; }

    var grid = h("div", "grid rev"), left = h("div", "col"), right = h("div", "col");

    var main = h("section", "card main-card");
    main.appendChild(h("div", "area", esc(x.area) + " vs " + esc(y.area)));
    main.appendChild(h("div", "analysis", esc(compareText(x, y))));
    var p = h("div", "pair");
    [x, y].forEach(function (r) {
      var col = h("div");
      var panel = crowdPanel(r, "big", h("div", null, "<b>" + esc(r.area) + "</b> " + badge(r)));
      col.appendChild(panel);
      if (shown(r, r.temp)) {
        var tp = h("div", "panel");
        tp.appendChild(h("div", "muted", "기온"));
        tp.appendChild(tempGauge(r, true, true));
        col.appendChild(tp);
      }
      p.appendChild(col);
    });
    main.appendChild(p);
    main.appendChild(h("div", "note right", "인구혼잡도는 서울시 API의 4단계 분류입니다."));
    left.appendChild(main);

    [
      pairCard("도로 교통상황", x, y, x.traffic, y.traffic, function (r) { return fit([levelDonut(r.traffic_level, TRAFFIC, TRAFFIC_ARC, TRAFFIC_TEXT, "")]); }),
      pairCard("강수확률", x, y, x.rain_chance, y.rain_chance, function (r) { return rainGauge(r, true, true); }),
      pairCard("미세먼지", x, y, x.dust, y.dust, function (r) { var d = dustValue(r); d.className += " small right"; return d; }, "auto"),
      pairCard("추정 인구", x, y, x.population, y.population, function (r) {
        var v = h("div", "value small right", esc(fmtPeople(r.population)));
        if (r.population == null) v.style.color = MUTED;
        return v;
      }, "auto")
    ].forEach(function (c) { if (c) right.appendChild(c); });

    grid.appendChild(left); grid.appendChild(right);
    root.appendChild(grid);
  }

  // ---------- 지역 목록 정렬 ----------
  // 기본은 가나다순, 나머지는 값이 큰(나쁜/높은) 순. 값이 없는 지역은 맨 아래, 같으면 가나다순.
  var SORTS = [
    ["name", "가나다순"], ["level", "인구혼잡도 높은 순"], ["traffic_level", "도로 교통 막히는 순"],
    ["dust", "미세먼지 나쁜 순"], ["temp", "기온 높은 순"], ["rain_chance", "강수확률 높은 순"]
  ];
  function byName(a, b) { return a.area.localeCompare(b.area, "ko"); }
  function sortValue(r, key) {
    if (key === "dust") { var i = DUST.indexOf(r.dust); return i < 0 ? null : i; }
    return r[key] == null ? null : r[key];
  }
  function sortRows(rows, key) {
    return rows.slice().sort(function (a, b) {
      if (key !== "name") {
        var va = sortValue(a, key), vb = sortValue(b, key);
        if (va == null && vb != null) return 1;
        if (vb == null && va != null) return -1;
        if (va != null && vb != null && va !== vb) return vb - va;
      }
      return byName(a, b);
    });
  }

  // ---------- 화면: 전체 현황 ----------
  function viewOverview(root) {
    var crowd = [0, 0, 0, 0], traffic = [0, 0, 0], dust = [0, 0, 0, 0];
    var cu = 0, tu = 0, du = 0;
    RECORDS.forEach(function (r) {
      if (r.level) crowd[r.level - 1]++; else cu++;
      if (r.traffic_level) traffic[r.traffic_level - 1]++; else if (shown(r, r.traffic)) tu++;
      var di = DUST.indexOf(r.dust); if (di >= 0) dust[di]++; else if (shown(r, r.dust)) du++;
    });
    var grid = h("div", "grid ov"), left = h("div", "col"), right = h("div", "col");
    var dg = h("div", "dust-grid", DUST.map(function (d, i) {
      return '<div><b style="color:' + CROWD_TEXT[i] + '">' + dust[i] + '</b><span class="muted">' + dustLabel(d) + "</span></div>";
    }).join(""));
    var dc = card("미세먼지 농도", dg, null, "auto");
    if (du) dc.appendChild(h("div", "mini-title", "정보 없음 " + du + "곳"));
    left.appendChild(dc);
    left.appendChild(card("인구혼잡도 분포", distributionDonut(crowd, CROWD, CROWD_ARC, cu)));
    left.appendChild(card("도로 교통 분포", distributionDonut(traffic, TRAFFIC, TRAFFIC_ARC, tu)));

    var main = h("section", "card");
    main.appendChild(h("h3", null, "지역 목록"));
    var tools = h("div", "picker nowrap");
    var q = h("input"); q.placeholder = "지역명 검색"; q.value = state.q || "";
    var sort = h("select", null, SORTS.map(function (o) { return '<option value="' + o[0] + '">' + o[1] + "</option>"; }).join(""));
    sort.value = state.sort || "name";
    tools.appendChild(q); tools.appendChild(sort); main.appendChild(tools);
    var wrap = h("div", "table-wrap"); main.appendChild(wrap);
    function draw() {
      state.q = q.value; state.sort = sort.value;
      var key = q.value.trim().toLowerCase();
      var rows = RECORDS.filter(function (r) { return !key || r.area.toLowerCase().indexOf(key) >= 0; });
      rows = sortRows(rows, sort.value);
      if (!rows.length) { wrap.innerHTML = '<div class="empty">검색 결과가 없습니다.</div>'; return; }
      wrap.innerHTML = "<table><thead><tr><th>지역</th><th>인구혼잡도</th><th>도로 교통</th><th>기온</th><th>강수확률</th><th>미세먼지</th><th></th></tr></thead><tbody>" +
        rows.map(function (r) {
          function cell(v, text) { return shown(r, v) ? esc(text) : '<span class="muted">-</span>'; }
          var lv = r.level ? '<span class="dot" style="background:' + CROWD_ARC[r.level - 1] + '"></span>' : "";
          var tl = r.traffic_level ? '<span class="dot" style="background:' + TRAFFIC_ARC[r.traffic_level - 1] + '"></span>' : "";
          return '<tr data-area="' + esc(r.area) + '"><td>' + esc(r.area) + "</td><td>" + lv + esc(r.congestion || "정보 없음") +
            "</td><td>" + (shown(r, r.traffic) ? tl + esc(r.traffic || "정보 없음") : '<span class="muted">-</span>') +
            "</td><td>" + cell(r.temp, fmtTemp(r.temp)) + "</td><td>" + cell(r.rain_chance, fmtRain(r.rain_chance)) +
            "</td><td>" + cell(r.dust, dustLabel(r.dust)) + "</td><td>" + tableBadge(r) + "</td></tr>";
        }).join("") + "</tbody></table>";
    }
    q.addEventListener("input", draw); sort.addEventListener("change", draw);
    wrap.addEventListener("click", function (e) {
      var tr = e.target.closest("tr[data-area]");
      if (tr) { state.area = tr.getAttribute("data-area"); go("area"); }
    });
    draw();
    right.appendChild(main);
    grid.appendChild(left); grid.appendChild(right);
    root.appendChild(grid);
  }

  // ---------- 화면 전환 ----------
  function renderView() {
    var overview = state.view === "overview";
    document.getElementById("title").textContent = overview ? "서울 실시간 도시데이터" : VIEWS[state.view];
    document.getElementById("subtitle").textContent = overview ? "전체 현황" : "";
    Array.prototype.forEach.call(document.querySelectorAll("#menu button"), function (b) {
      if (b.getAttribute("data-view") === state.view) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    var root = document.getElementById("view");
    root.innerHTML = "";
    ({ area: viewArea, compare: viewCompare, overview: viewOverview })[state.view](root);
    var hash = "#" + state.view;
    if (state.view === "area" && state.area) hash += "=" + encodeURIComponent(state.area);
    // 미리보기 iframe(about:srcdoc) 등에서는 주소 변경이 막히므로 실패해도 무시한다.
    try { if (location.hash !== hash) history.replaceState(null, "", hash); } catch (e) { /* 무시 */ }
  }
  function go(view) { state.view = view; renderView(); window.scrollTo(0, 0); }

  Array.prototype.forEach.call(document.querySelectorAll("#menu button"), function (b) {
    b.addEventListener("click", function () { go(b.getAttribute("data-view")); });
  });

  if (RECORDS.length) {
    state.area = RECORDS[0].area;
    state.a = RECORDS[0].area;
    state.b = (RECORDS[1] || RECORDS[0]).area;
  }
  var m = /^#(area|compare|overview)(?:=(.*))?$/.exec(location.hash);
  if (m) {
    state.view = m[1];
    if (m[2]) { var name = decodeURIComponent(m[2]); if (BY_NAME[name]) state.area = name; }
  }
  if (!RECORDS.length) {
    document.getElementById("view").innerHTML = '<div class="empty">표시할 데이터가 없습니다.</div>';
  } else {
    renderView();
  }
})();
</script>
</body>
</html>
"""
