# 서울 실시간 도시데이터 | Seoul Real-Time Urban Data

서울시 **실시간 도시데이터 API**를 활용하여 서울 주요 **121개 지역**의 인구 혼잡도·추정 인구·날씨·도로 교통 정보를 조회하고, 두 지역의 혼잡도를 비교하는 Python 객체지향 프로그래밍(OOP) 팀 프로젝트입니다.

> **문서 기준:** `review/final-demo(121place)` 브랜치의 2026-11-28 ZIP 파일. **현재 이 브랜치는 콘솔 기반 프로그램**입니다. 웹 대시보드, 수동 갱신 버튼, `live_server.py` 등은 *통합 전* 기능이므로 아래에서 별도로 구분합니다.

## 주요 기능

| 기능 | 설명 |
| --- | --- |
| 지역 목록 | `src/places.csv`에서 121개 지역의 이름·API 코드를 읽어 `Place` 객체로 관리 |
| 지역 검색·선택 | 검색어 입력 후 번호 선택; 검색어 없이 **Enter**를 누르면 전체 지역 목록 표시 |
| 단일 지역 조회 | 혼잡도, 추정 인구 범위의 중간값, 기온, 도로 교통상황 등을 조회·출력 |
| 두 지역 비교 | 서로 다른 두 지역의 혼잡도 비교 및 기온 평균 등 분석 결과 출력 |
| 시각화 | Matplotlib로 단일 지역 및 두 지역 비교 차트 생성 |
| 데이터 공급자 교체 | `DataProvider` 추상 클래스를 통한 API 공급자 및 샘플 공급자 교체 |

API 응답이 없거나 인증키가 설정되지 않은 경우 샘플 데이터로 대체될 수 있습니다. **실제 관측값과 시연용 데이터를 혼동하지 마세요.** 미제공 정보는 임의의 수치로 채우지 않습니다.

## 실행 환경

- Python 3.10 이상 권장
- Windows PowerShell / VS Code 기준 안내
- 패키지: `requests`, `matplotlib` (`requirements.txt`)

### 1. 다운로드 및 실행

GitHub에서 `review/final-demo(121place)` 브랜치를 선택하고 **Code → Download ZIP**을 눌러 압축을 풉니다. VS Code에서 `requirements.txt`, `run.cmd`, `src` 폴더가 보이는 **프로젝트 최상위 폴더**를 엽니다.

PowerShell 터미널에서:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\main.py
```

또는 가상환경을 설정한 경우 `\.run.cmd`가 아닌 다음 명령을 실행합니다.

```powershell
.\run.cmd
```

실행하면 콘솔 메뉴가 표시됩니다.

```text
1. 지역 정보 조회
2. 두 지역 혼잡도 비교 (그래프)
3. 종료
```

### 2. 실제 서울시 API 인증키 연결

[서울 열린데이터광장 — 서울시 실시간 도시데이터](https://data.seoul.go.kr/dataList/OA-21285/F/1/datasetView.do)에서 발급받은 인증키를 현재 **PowerShell 세션**의 환경변수로 설정합니다.

```powershell
$env:SEOUL_API_KEY="본인의_인증키"
.\.venv\Scripts\python.exe src\main.py
```

인증키를 터미널 기록에 그대로 남기고 싶지 않다면:

```powershell
$secureApiKey = Read-Host '서울시 API 키' -AsSecureString
$env:SEOUL_API_KEY = [System.Net.NetworkCredential]::new('', $secureApiKey).Password
.\.venv\Scripts\python.exe src\main.py
```

API 키는 `.py`, CSV, README 또는 GitHub 커밋에 기록하지 않습니다. 환경변수는 새 터미널을 열면 다시 설정해야 할 수 있습니다.

### 3. 테스트

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

테스트 통과 개수는 실행 환경과 커밋에 따라 달라질 수 있으므로 **실제 터미널에서 출력된 결과**를 기준으로 기록합니다. 단위 테스트 통과가 실제 API 연결 성공을 뜻하지는 않습니다.

## 클래스와 모듈 구조

| 클래스/모듈 | 역할 |
| --- | --- |
| `MainApp` | 지역 선택 → 조회 → 분석 → 출력의 실행 순서 관리 |
| `AreaManager` | CSV 지역 목록 로딩, 검색 및 단일 지역 조회 |
| `LocationSelector` | 사용자 입력에 따른 한 지역/두 지역 선택 |
| `Place` | 지역명(`area_name`)과 API 지역 코드(`area_code`) 저장 |
| `DataProvider` *(추상 클래스)* | `get_data(place) -> UrbanData` 공통 계약 정의 |
| `SeoulAPI` | 서울시 API 요청과 원본 응답 변환 |
| `SampleDataProvider` | API가 없을 때 시연용 데이터 제공 |
| `UrbanData` | 조회된 도시데이터 보관 |
| `DataAnalyzer` | 혼잡도 비교, 추정 인구 중간값 및 평균 기온 계산 |
| `Dashboard` | 사용자에게 콘솔 분석 결과 출력·차트 실행 연결 |
| `congestion_chart.py` | Matplotlib 그래프 생성에 사용하는 모듈(클래스 아님) |
| `congestion_levels.py` | 혼잡도 단계·비교 상태 공통 기준 모듈 |

### SOLID 적용

- **SRP (단일 책임):** 지역 관리(`AreaManager`), 사용자 선택(`LocationSelector`), API 조회(`SeoulAPI`), 분석(`DataAnalyzer`), 화면 출력(`Dashboard`) 분리
- **OCP / LSP:** `SeoulAPI`와 `SampleDataProvider`가 `DataProvider`의 `get_data()`를 각각 구현하여 공급자 교체 가능
- **ISP:** `DataProvider`는 데이터 획득에 필요한 최소 메서드만 정의
- **DIP:** `MainApp`은 공급자를 생성자에서 주입받고 추상 타입 `DataProvider`를 사용

```python
from abc import ABC, abstractmethod

class DataProvider(ABC):
    @abstractmethod
    def get_data(self, place):
        pass

class SeoulAPI(DataProvider):
    def get_data(self, place):
        ...  # 서울시 API 요청 후 UrbanData 반환

class SampleDataProvider(DataProvider):
    def get_data(self, place):
        ...  # 샘플 UrbanData 반환
```

위 코드는 **설명용 축약 예시**이며, 실제 구현은 `src/data_provider.py`, `src/seoul_api.py`, `src/sample_data_provider.py`를 참고합니다.

## 프로젝트 파일 구조 (현재 브랜치)

```text
Seoul-Real-Time-Urban-Data/
├── src/
│   ├── main.py
│   ├── area_manager.py
│   ├── places.csv
│   ├── location_selector.py
│   ├── place.py
│   ├── data_provider.py
│   ├── seoul_api.py
│   ├── sample_data_provider.py
│   ├── urban_data.py
│   ├── data_analyzer.py
│   ├── dashboard.py
│   ├── congestion_chart.py
│   └── congestion_levels.py
├── tests/
├── docs/
├── experiments/
├── images/
├── .github/workflows/tests.yml
├── CONTRIBUTING.md
├── requirements.txt
├── requirements-dev.txt
├── run.cmd
└── README.md
```

`src/places.csv`는 `area_name,area_code` 열을 사용합니다. CSV 내용을 수정할 때는 서울시가 지원하는 공식 지역명·코드를 유지하고 중복 지역명이 발생하지 않도록 관리해야 합니다.

## 데이터 정확성과 결측값 처리

- `api`: 서울시 API 원본 응답에서 변환한 값
- `sample`: 시연용 값으로 실제 관측값이 아님
- `None` 및 빈 항목: 해당 시각의 원본 데이터 누락, 미지원 항목, 요청 또는 파싱 실패 여부를 점검해야 함
- 혼잡도와 날씨는 **갱신 시각이 다를 수 있음**; 웹 전환 시 가능하면 각 관측 시각을 구분하여 표시
- 미세먼지 **PM10**, 초미세먼지 **PM2.5**, 통합대기환경지수는 서로 다른 지표이므로 비교하거나 대신 표시하지 않음
- 공식 응답에 `점검중` 등 상태값이 포함된 경우 임의로 `좋음`으로 바꾸지 않음
- 인증키가 유효하다고 모든 지역·모든 지표에 값이 항상 존재하는 것은 아님

## 웹 대시보드 통합 시 안내 (현재 브랜치에는 미포함)

> 웹사이트 기능은 `review/final-demo(121place)-dashboard` 계열에서 별도 개발한 내용으로, **이 ZIP에 `live_server.py`, `web/index.html`, `src/build_site.py`가 존재한다고 가정하면 안 됩니다.** 실제로 병합한 뒤 파일 경로와 명령어를 확인하고 이 절을 업데이트하세요.

웹 기능을 통합할 때 점검할 항목:

1. 기존 콘솔용 `src/main.py`를 유지할지, 웹 빌드 진입점으로 대체할지 결정
2. `SeoulAPI`의 데이터 모델과 `RecordBuilder`/웹 렌더러의 필드 이름 정합성 확인
3. API의 미세먼지(PM10) 원본 등급과 `점검중` 등 상태 보존
4. 기상정보가 없는 장소는 실제 값을 조작하지 않고 별도 상태로 표시
5. 수동 갱신 버튼이 로컬 Python 서버에서 **실제 API 재조회**를 수행하는지 확인
6. GitHub Pages 같은 정적 호스팅에서는 버튼만으로 Python 서버를 실행할 수 없다는 점 구분
7. 데이터 출처(`api`/`saved`/`sample`/`unavailable`)와 관측 시각 표시

## GitHub 협업

- `main`에 직접 커밋하지 않고 작업 브랜치에서 수정합니다.
- 수정 후 테스트 결과를 확인하고 커밋한 다음 팀원 리뷰를 위한 Pull Request를 생성합니다.
- 예시 커밋 메시지: `docs: update README for 121-place console project`
- 자세한 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.

## 라이선스

MIT License — [License](License)
