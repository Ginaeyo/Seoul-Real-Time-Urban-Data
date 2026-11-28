"""GitHub Pages에 올릴 웹 대시보드를 만드는 스크립트.

흐름: AreaManager(places.csv 121곳) → SeoulAPI → DataAnalyzer → Dashboard → site/

실행:
    python src/build_site.py            # site/index.html 생성
    python src/build_site.py --out docs # 다른 폴더에 저장

환경 변수:
    SEOUL_API_KEY  서울 열린데이터광장 인증키 (없으면 저장된 값 또는 샘플)
    SITE_URL       배포된 Pages 주소. 이전 data.json에서 마지막 성공 값과 추이 기록을 이어 간다.

API 키가 없거나 요청에 실패한 지역은
  1) 이전 data.json에 저장된 마지막 실시간 값(source="saved")을 쓰고,
  2) 그것도 없으면 SampleDataProvider의 샘플 값(source="sample")을 쓴다.
한 곳이라도 실시간 값이 아니면 화면 상단에 FAILURE_NOTICE를 띄운다.
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

from area_manager import AreaManager
from dashboard import FAILURE_NOTICE, Dashboard
from data_analyzer import DataAnalyzer
from place import Place
from seoul_api import SeoulAPI

KST = timezone(timedelta(hours=9))
HISTORY_LIMIT = 48
MAX_WORKERS = 8


def load_previous(out_dir, site_url=None):
    """이전 data.json을 읽는다. 로컬 파일 → 배포된 사이트 순서로 찾고, 없으면 {}."""
    local_path = os.path.join(out_dir, "data.json")
    if os.path.exists(local_path):
        try:
            with open(local_path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass

    if site_url:
        url = site_url.rstrip("/") + "/data.json"
        try:
            response = requests.get(url, timeout=10)
            if response.ok:
                data = response.json()
                if isinstance(data, dict):
                    return data
        except (requests.RequestException, ValueError):
            print("이전 기록을 불러오지 못했습니다.")
    return {}


def saved_records(previous):
    """이전 결과에서 실시간 값(또는 이미 저장된 값)만 지역명으로 모은다."""
    saved = {}
    for record in previous.get("areas", []):
        if (isinstance(record, dict) and isinstance(record.get("area"), str)
                and record.get("source") in ("api", "saved")):
            saved[record["area"]] = record
    return saved


def merge_history(previous, snapshot, limit=None):
    limit = limit or HISTORY_LIMIT
    history = [
        h for h in previous.get("history", [])
        if isinstance(h, dict) and isinstance(h.get("t"), str)
        and isinstance(h.get("values"), dict) and h["t"] != snapshot["t"]
    ]
    history.append(snapshot)
    history.sort(key=lambda h: h["t"])
    return history[-limit:]


def collect_records(area_manager, api, analyzer, dashboard, saved=None):
    """모든 지역을 조회해 화면용 기록 목록을 만든다."""
    saved = saved or {}
    places = [
        area if isinstance(area, Place) else Place(str(area))
        for area in getattr(area_manager, "areas", [])
    ]

    def fetch(place):
        try:
            return api.get_data(place)
        except Exception:  # 한 지역이 실패해도 나머지는 계속 만든다.
            return None

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(fetch, places))

    records = []
    for place, urban_data in zip(places, results):
        source = dashboard.detect_source(urban_data)
        if source != "api" and place.area_name in saved:
            record = dict(saved[place.area_name])
            record["source"] = "saved"
            records.append(record)
            continue
        analysis = None
        if urban_data is not None:
            analysis = analyzer.analyze_congestion(getattr(urban_data, "congestion", None))
        records.append(dashboard.to_record(place, urban_data, analysis, source))
    return records


def build(out_dir="site", site_url=None, area_manager=None, api=None,
          analyzer=None, dashboard=None, now=None):
    area_manager = area_manager or AreaManager()
    api = api or SeoulAPI()
    analyzer = analyzer or DataAnalyzer()
    dashboard = dashboard or Dashboard()
    now = now or datetime.now(KST)
    generated_at = now.isoformat(timespec="seconds")

    previous = load_previous(out_dir, site_url)
    records = collect_records(area_manager, api, analyzer, dashboard, saved_records(previous))
    notice = None
    if any(r["source"] != "api" for r in records):
        notice = FAILURE_NOTICE

    history = merge_history(previous, dashboard.snapshot(records, generated_at))
    path = dashboard.write_site(out_dir, records, history, generated_at, notice=notice)
    live = sum(r["source"] == "api" for r in records)
    print(f"완료: {path} (실시간 {live}/{len(records)}곳, 기록 {len(history)}회)")
    return path


def main():
    parser = argparse.ArgumentParser(description="서울 실시간 도시데이터 웹 대시보드 생성")
    parser.add_argument("--out", default="site", help="저장할 폴더 (기본: site)")
    args = parser.parse_args()
    build(out_dir=args.out, site_url=os.getenv("SITE_URL"))


if __name__ == "__main__":
    main()
