# 서울 실시간 도시데이터

서울 주요 장소 121곳의 인구혼잡도, 도로 교통상황, 기상 정보를 조회하고 비교하는 객체지향 프로그래밍 팀 프로젝트입니다.

[웹 대시보드 열기](https://ginaeyo.github.io/Seoul-Real-Time-Urban-Data/)

## 주요 기능

- **전체 현황**에서 지역별 혼잡도와 교통 상태를 확인합니다.
- **지역 상세**에서 추정 인구, 기온, 강수확률, PM10과 제공된 관측 시각을 확인합니다. 추정 인구는 API가 제공한 범위의 정수 중간값입니다.
- **두 지역 비교**에서 선택한 장소의 지표를 나란히 확인합니다.
- 값이 없는 항목은 화면에 `—`로 표시합니다. PM10 값이 `점검중`으로 제공되면 해당 상태를 유지합니다.

## Windows에서 실행

저장소 루트의 PowerShell에서 실행합니다. GitHub Actions는 Python 3.12를 사용합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.cmd
```

`run.cmd`는 `site/index.html`과 `site/data.json`을 생성합니다. 화면을 열려면 다음 명령을 실행합니다.

```powershell
Start-Process .\site\index.html
```

다른 운영체제에서는 가상 환경에 의존성을 설치한 뒤 `python src/main.py`를 실행합니다.

## 데이터 출처와 새로고침

API 키를 설정하지 않으면 로컬 빌드는 샘플 데이터를 사용합니다. 키를 설정한 빌드는 서울시 API를 조회하고, 조회에 실패한 지역은 직전 `data.json`의 저장값을 사용합니다. 저장값도 없으면 해당 지역을 정보 없음으로 표시합니다.

[서울시 실시간 도시데이터 API](https://data.seoul.go.kr/dataList/OA-21285/F/1/datasetView.do)에서 받은 키를 현재 PowerShell 세션에 설정하고 로컬 갱신 서버를 실행할 수 있습니다.

```powershell
$secureApiKey = Read-Host '서울시 API 키를 입력하세요' -AsSecureString
$env:SEOUL_API_KEY = [System.Net.NetworkCredential]::new('', $secureApiKey).Password
.\.venv\Scripts\python.exe src\live_server.py
```

[로컬 대시보드](http://127.0.0.1:8000/)의 **최신 데이터 갱신** 버튼은 API 재조회를 요청합니다. GitHub Pages에서는 버튼이 새로 게시된 데이터를 확인합니다. 페이지 생성 시각과 관측 시각은 구분하여 표시합니다.

## 설계와 테스트

| 구성 요소 | 역할 |
|---|---|
| `MainApp` | 지역 조회, 레코드 생성 및 렌더링 순서를 관리 |
| `AreaManager`, `Place`, `UrbanData` | 지역 목록과 도시 데이터 관리 |
| `DataProvider` | `SeoulAPI`, `SavedDataProvider`, `SampleDataProvider`, `UnavailableDataProvider`의 공통 조회 계약 |
| `DataAnalyzer`, `RecordBuilder` | 혼잡도 단계와 추정 인구를 계산하고 화면용 데이터를 구성 |
| `DashboardRenderer` | HTML과 JSON 렌더러의 공통 출력 계약 |

`MainApp`은 생성자에서 공급자와 렌더러를 받습니다. 클래스 관계와 데이터 흐름은 [아키텍처 문서](docs/architecture.md)를 참고하세요.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

GitHub Actions는 `main` 대상 PR과 `main` 변경 시 테스트를 실행합니다. 배포 workflow와 GitHub 작업 절차는 [팀원용 작업 안내](CONTRIBUTING.md)를 참고하세요.

## UML 클래스 다이어그램

```mermaid
classDiagram
    class DataProvider {
        <<abstract>>
        +get_data(place) UrbanData
    }
    class DashboardRenderer {
        <<abstract>>
        +render(snapshot) Path
    }
    class AreaSource {
        <<interface>>
        +get_areas() List~Place~
    }
    class SnapshotBuilder {
        <<interface>>
        +build(place, urban_data) dict
        +build_snapshot(records, generated_at) DashboardSnapshot
    }
    class MainApp {
        +build() DashboardSnapshot
    }
    class DataAnalyzer {
        +analyze_congestion(congestion)
        +traffic_level(traffic)
        +calculate_population_midpoint(urban_data)
    }
    class DashboardSnapshot {
        +generated_at
        +notice
        +records
    }
    direction LR
    MainApp --> DataProvider
    MainApp --> AreaSource
    MainApp --> SnapshotBuilder
    MainApp --> DashboardRenderer
    MainApp ..> DashboardSnapshot
    AreaSource <|.. AreaManager
    AreaManager --> Place
    SnapshotBuilder <|.. RecordBuilder
    RecordBuilder --> DataAnalyzer
    RecordBuilder ..> UrbanData
    RecordBuilder ..> DashboardSnapshot
    DataProvider ..> Place : input
    DataProvider ..> UrbanData : output
    DataProvider <|-- SeoulAPI
    DataProvider <|-- SavedDataProvider
    DataProvider <|-- SampleDataProvider
    DataProvider <|-- UnavailableDataProvider
    SeoulAPI --> DataProvider : fallback
    SavedDataProvider --> DataProvider : fallback
    DashboardRenderer <|-- HtmlDashboardRenderer
    DashboardRenderer <|-- JsonDataRenderer
    HtmlDashboardRenderer --> Dashboard
```

## 팀원 역할

| 팀원 | 담당 |
|---|---|
| 에르덴자야 (Ginaeyo) | 프로젝트 관리, 문서, 추상 클래스와 SOLID, 웹 변경 사항 통합 및 배포 |
| 할리오나 (Liuka0715) | 서울시 API 연동 및 실시간 데이터 수집 |
| 민경환 (Kimmolang11) | `Place`, `UrbanData`, `MainApp`과 SOLID 설계 개선 |
| 원미혜 (Today0505) | 웹 대시보드 및 GitHub Pages 연동 |
| 김효중 (a01056405156-ctrl) | 지역 관리·분석, 로컬 갱신, 빈 값 및 PM10 상태 표시 |

[MIT 라이선스](License)
