"""site/data.json에 저장된 지역별 데이터 출처 및 누락 항목을 진단합니다.

실행: python src/diagnose_missing.py
네트워크 요청 없이 현재 저장된 결과만 분석합니다.
"""
import json
from collections import Counter
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "site" / "data.json"
FIELDS = {
    "congestion": "인구 혼잡도",
    "population": "추정 인구",
    "traffic": "도로 교통",
    "temp": "기온",
    "rain_chance": "강수확률",
    "dust": "미세먼지(PM10)",
}


def main():
    if not DATA_PATH.is_file():
        raise SystemExit("site/data.json이 없습니다. 먼저 python src/main.py를 실행하세요.")
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    records = data.get("records", [])
    print(f"페이지 생성 시각: {data.get('generated_at')}")
    print(f"지역 수: {len(records)}")
    print("데이터 출처:", dict(Counter(r.get("source", "unknown") for r in records)))
    for field, label in FIELDS.items():
        missing = [r for r in records if r.get(field) is None]
        by_source = Counter(r.get("source", "unknown") for r in missing)
        print(f"{label}: 값 없음 {len(missing)}곳 / 원인 단서(출처별) {dict(by_source)}")
        if missing:
            print("  예:", ", ".join(r.get("area", "?") for r in missing[:8]))
    print("\n주의: API 출처에서 개별 항목이 누락된 경우, 정확한 이유는 해당 시간의 원본 API 응답을 확인해야 합니다.")


if __name__ == "__main__":
    main()
