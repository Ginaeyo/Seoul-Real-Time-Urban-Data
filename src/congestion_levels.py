"""분석과 시각화가 공유하는 혼잡도·교통 기준, 데이터 출처, 비교 상태."""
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

# 같은 그룹끼리만 순위·평균을 계산한다. 그룹이 없는 출처(UNAVAILABLE 등)는 비교하지 않는다.
# 새 출처를 추가할 때는 이 표를 함께 검토한다.
COMPARABLE_SOURCES = MappingProxyType({API: "live", SAVED: "live", SAMPLE: "sample"})

SAMPLE_SUFFIX = " (샘플)"


def _clean(label):
    return label.replace(SAMPLE_SUFFIX, "").strip() if isinstance(label, str) else ""


def normalize_congestion(congestion):
    clean = _clean(congestion)
    return LEVELS.get(clean), clean if clean in LEVELS else "정보 없음"


def normalize_traffic(traffic):
    clean = _clean(traffic)
    return TRAFFIC_LEVELS.get(clean), clean if clean in TRAFFIC_LEVELS else "정보 없음"
