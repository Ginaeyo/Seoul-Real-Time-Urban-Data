# 웹 대시보드 아키텍처

`src/main.py`는 `src/places.csv`의 서울 주요 장소 121곳을 순회해 정적 대시보드와 JSON을 생성합니다. 브라우저는 이 데이터를 이용해 전체 현황, 지역 상세, 두 지역 비교를 표시합니다.

## 데이터 흐름

1. `create_app()`은 지역 목록, 데이터 공급자, 레코드 빌더, 렌더러와 시계를 만들고 `MainApp`에 주입합니다.
2. `AreaManager.get_areas()`는 지역명과 API 코드를 담은 `Place` 목록을 반환합니다.
3. `DataProvider.get_data(place)`는 `UrbanData`를 반환합니다. `SeoulAPI`는 API 응답에서 필요한 필드를 읽고 검증합니다.
4. `RecordBuilder.build()`는 `DataAnalyzer`의 혼잡도·교통 단계와 추정 인구 중간값을 사용해 화면용 레코드를 만듭니다.
5. `RecordBuilder.build_snapshot()`은 레코드, 페이지 생성 시각, 출처 안내를 `DashboardSnapshot`으로 구성합니다.
6. `HtmlDashboardRenderer`는 `Dashboard`를 사용해 `index.html`을 만들고, `JsonDataRenderer`는 `data.json`을 작성합니다.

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

## SOLID 적용

| 원칙 | 구현 |
|---|---|
| 단일 책임 | DataAnalyzer는 계산하고 RecordBuilder는 화면용 레코드를 구성합니다. |
| 개방 폐쇄 | DashboardRenderer를 구현한 출력 객체를 추가하면 MainApp의 렌더링 반복 로직을 재사용할 수 있습니다. |
| 리스코프 치환 | 각 DataProvider가 같은 get_data(Place) 계약으로 UrbanData를 반환합니다. |
| 인터페이스 분리 | AreaSource는 지역 조회를, SnapshotBuilder는 레코드와 스냅샷 생성을 정의합니다. |
| 의존성 역전 | MainApp은 생성자로 공급자와 협력 객체를 받고 create_app()이 구체 구현을 연결합니다. |

## 출처와 관측 시각

- API 키가 있는 빌드는 `SeoulAPI`를 사용합니다. 실패한 장소는 `SavedDataProvider`를 거쳐 이전 레코드를 사용하고, 이전 값도 없으면 `UnavailableDataProvider`가 정보 없음 레코드를 반환합니다.
- API 키를 지정하지 않은 로컬 빌드는 샘플 데이터를 사용합니다. 화면은 `data_source`의 `api`, `saved`, `sample`, `unavailable` 값을 기준으로 출처를 구분합니다.
- `generated_at`은 페이지 생성 시각입니다. `updated_at`은 API에서 선택한 기준 시각이며, 인구 관측 시각을 우선합니다. `weather_updated_at`은 API의 기상 관측 시각을 담습니다.
- 누락된 기상 항목은 빈 값으로 유지합니다. PM10의 `점검중`처럼 API가 제공하는 상태는 화면용 레코드에 남깁니다.

## 갱신 방식

로컬 `src/live_server.py`의 `POST /refresh`는 새 스냅샷을 생성합니다. GitHub Pages에서는 Actions가 스냅샷을 생성해 배포하고, 브라우저의 갱신 버튼은 게시된 `data.json`을 다시 확인합니다.
