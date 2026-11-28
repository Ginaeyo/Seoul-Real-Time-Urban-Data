"""분석과 웹 대시보드 변환이 공유하는 혼잡도·교통 기준, 데이터 출처, 비교 상태."""
from types import MappingProxyType

LEVELS = MappingProxyType({"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4})
TRAFFIC_LEVELS = MappingProxyType({"원활": 1, "서행": 2, "정체": 3})

FIRST_MORE = "first_more"
SECOND_MORE = "second_more"
EQUAL = "equal"
UNKNOWN = "unknown"
MIXED_SOURCES = "mixed_sources"

# UrbanData.data_source 값
API = "api"                  # 이번 조회에서 받은 실시간 값
SAVED = "saved"              # 직전 배포 때 저장된 실시간 값
SAMPLE = "sample"            # 시연용 값
UNAVAILABLE = "unavailable"  # 제공할 값 없음

SAMPLE_SUFFIX = " (샘플)"


def _clean(label):
    return label.replace(SAMPLE_SUFFIX, "").strip() if isinstance(label, str) else ""


def normalize_congestion(congestion):
    clean = _clean(congestion)
    return LEVELS.get(clean), clean if clean in LEVELS else "정보 없음"


def normalize_traffic(traffic):
    clean = _clean(traffic)
    return TRAFFIC_LEVELS.get(clean), clean if clean in TRAFFIC_LEVELS else "정보 없음"
