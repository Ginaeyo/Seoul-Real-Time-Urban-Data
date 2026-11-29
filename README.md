# 서울 실시간 도시데이터 웹 대시보드

서울시 **실시간 도시데이터 API**로 서울 주요 **121개 장소**의 인구 혼잡도, 추정 인구, 도로 교통, 기온·강수확률·미세먼지(PM10) 등을 조회하고, **지역 상세 / 두 지역 비교 / 전체 현황** 화면으로 보여 주는 객체지향 프로그래밍(OOP) 팀 프로젝트입니다.

> **대상 코드:** 웹 대시보드와 수동 갱신 서버가 들어 있는 `Seoul-Real-Time-Urban-Data-review-final-demo-121place-dashboard` 버전(수동 갱신·PM10 처리 보완본). `review/final-demo(121place)`의 **콘솔 전용 코드만** 내려받았다면, 아래 `src/live_server.py`, `web/index.html`, 렌더러 등의 웹 관련 파일이 없으므로 이 README대로 실행되지 않습니다. 웹 기능을 해당 브랜치에 먼저 통합해야 합니다.

## 1. 실행 환경

- Windows 10/11, VS Code, Python 3.10 이상 권장
- 인터넷 연결 및 서울 열린데이터광장에서 발급한 **서울 실시간 도시데이터 API 인증키**
- 브라우저(Chrome 등)

최상위 폴더에는 `requirements.txt`, `src/`, `web/`이 있어야 합니다. `src/live_server.py`가 있는지도 확인하세요.

```text
프로젝트 폴더/
├── requirements.txt
├── src/
│   ├── main.py             # 서울시 데이터를 조회하고 웹 파일 생성
│   ├── live_server.py      # 로컬 웹 서버 및 '최신 데이터 갱신' 요청
│   ├── seoul_api.py        # 서울시 API 조회 및 응답 파싱
│   ├── area_manager.py     # 장소 CSV 로드
│   ├── places.csv          # 조회 대상 121개 장소
│   ├── record_builder.py   # 웹 표시용 데이터 변환
│   ├── html_renderer.py    # HTML 생성
│   ├── json_renderer.py    # JSON 생성
│   ├── diagnose_missing.py
│   └── check_pm10_raw.py
├── web/
│   └── index.html          # 웹 화면 템플릿
└── site/                   # 실행하면 생성 (GitHub 업로드 대상 아님)
    ├── index.html
    └── data.json
```

## 2. 처음 실행하기 — 웹사이트 열기

**① ZIP 압축 해제 → VS Code의 `파일 > 폴더 열기`로 프로젝트 최상위 폴더를 엽니다.** VS Code 메뉴 `터미널 > 새 터미널`에서 다음을 차례로 실행합니다(PowerShell 기준).

**② 패키지 설치**

```powershell
python -m pip install -r requirements.txt
```

**③ API 인증키 입력**

키를 명령 기록에 직접 남기지 않으려면 다음 방식을 사용합니다.

```powershell
$secureKey = Read-Host '서울시 API 인증키' -AsSecureString
$env:SEOUL_API_KEY = [System.Net.NetworkCredential]::new('', $secureKey).Password
```

이 설정은 **현재 터미널 세션**에서만 유지됩니다. 새 터미널을 열면 다시 입력해야 합니다. 인증키를 소스 코드, README, GitHub 커밋에 넣지 마세요.

**④ 최초 데이터 수집 및 웹페이지 생성**

```powershell
python src/main.py
```

정상 실행되면 `site/index.html`과 `site/data.json`이 생성되고 `지역 121곳 생성 ...` 및 `저장: ...`이 출력됩니다. 전체 지역을 순서대로 조회하므로 API 응답에 따라 실행 시간이 달라질 수 있습니다.

**⑤ 로컬 웹 서버 시작**

```powershell
python src/live_server.py
```

터미널에 `로컬 갱신 서버: http://127.0.0.1:8000`이 표시되면, 브라우저에서 **http://127.0.0.1:8000**을 엽니다. 서버 실행 중에는 해당 터미널을 닫지 마세요. 종료하려면 `Ctrl+C`를 누릅니다.

> `web_server.py`를 실행하는 방식이 아닙니다. `site/index.html`을 파일로 직접 열거나 `python -m http.server`만 실행하면 **최신 데이터 갱신 버튼으로 Python API를 재조회할 수 없습니다.** 반드시 `live_server.py`로 접속하세요.

## 3. 웹사이트 사용 방법

- **지역 상세:** 지역을 선택하면 해당 장소의 인구 혼잡도, 인구 추정값, 도로 교통, 기온, 미세먼지 등의 정보를 확인합니다.
- **두 지역 비교:** 두 장소를 선택하여 혼잡도와 기타 표시 항목을 비교합니다.
- **전체 현황:** 등록된 121개 장소의 데이터를 목록에서 확인·검색합니다.
- **↻ 최신 데이터 갱신:** 로컬 `live_server.py`로 접속했을 때 서버의 `POST /refresh` 요청을 통해 **121개 장소를 다시 조회하고** 웹 파일을 갱신합니다. 버튼 클릭 시각과 서울시 **인구·기상 관측 시각은 다를 수 있습니다**. 수집이 끝나면 화면에서 데이터 생성 시각·관측 시각을 확인하세요.

브라우저가 떠 있는 것만으로 서울시 원본 데이터가 즉시 갱신되지는 않습니다. 기존 정적 파일 갱신 여부 확인과 **실제 API 재조회**는 서로 다른 기능입니다.

## 4. 데이터 출처 및 '—' / '점검중' 표시

웹사이트는 데이터 출처를 구분합니다.

| 출처 | 의미 |
|---|---|
| `api` | 이번 수집 시 API 응답을 이용한 지역 데이터 |
| `saved` | API 재조회 실패 시 사용한 직전 저장값 |
| `sample` | 인증키가 없는 시연 환경의 가상 데이터 |
| `unavailable` | 사용할 수 있는 데이터가 없음 |

**`api`라고 해도 모든 세부 항목이 존재한다는 뜻은 아닙니다.** 원본 API가 일부 항목을 제공하지 않으면 그 항목은 `—`로 표시합니다. 값이 없다고 임의의 수치로 채우지 않습니다.

- **미세먼지(PM10) `점검중`:** 서울시 API의 `PM10_INDEX` 원본값이 `점검중`일 때 그대로 표시합니다. `PM10` 농도가 `0`으로 반환되더라도 관측값이 정상이라는 의미로 바꾸지 않습니다.
- **초미세먼지(PM2.5) 및 통합대기환경지수:** PM10과 **서로 다른 지표**입니다. 공식 사이트 비교 시 같은 항목과 같은 관측 시각을 비교해야 합니다.
- **가산디지털단지역 사례:** 인구·교통 데이터는 있더라도 API 응답에 기상 관측 정보가 없으면 기온·강수확률·PM10은 `—`로 표시됩니다.
- **강수확률:** 관측된 강수량이 아니라 제공된 예보값입니다.

## 5. 누락 데이터와 미세먼지 원본 확인

최초 생성 또는 새로고침 완료 후, 별도 터미널에서 프로젝트 최상위 폴더를 기준으로 실행하세요.

**항목별 값 누락 진단**

```powershell
python src/diagnose_missing.py
```

**특정 장소의 PM10 원본 확인** (같은 터미널에 `SEOUL_API_KEY` 설정 필요)

```powershell
python src/check_pm10_raw.py "홍대입구역(2호선)"
python src/check_pm10_raw.py "가산디지털단지역"
```

`PM10_INDEX`, `PM25_INDEX`, `AIR_IDX` 및 기상 관측 시각이 각각 무엇인지 확인하여 [서울 실시간 도시데이터 공식 화면](https://data.seoul.go.kr/SeoulRtd/)과 **같은 장소·관측 시각·지표**를 기준으로 비교합니다.

## 6. 웹 출력 구조 (OOP)

```text
AreaManager(places.csv)
   ↓ 121개 Place 객체
MainApp.build()
   ↓
DataProvider.get_data(place)
   ├─ SeoulAPI: 실제 API 조회
   └─ 대체 공급자: 이전 저장값 / 사용 불가 / 시연 데이터
   ↓ UrbanData
RecordBuilder + DataAnalyzer
   ↓ DashboardSnapshot
HtmlDashboardRenderer → site/index.html
JsonDataRenderer    → site/data.json
   ↓
live_server.py → http://127.0.0.1:8000
   ↓
브라우저 화면 및 수동 갱신 버튼
```

`DataProvider`는 데이터를 제공하는 공통 추상 클래스이고, 실제 API와 다른 제공 구현체는 `get_data()`를 각각 구현합니다. 웹 렌더러는 분석 결과를 화면에 표시할 형식으로 변환합니다.

## 7. GitHub 업로드와 배포 시 주의사항

- 팀 규칙에 맞춰 **작업 브랜치에 업로드 → Pull Request → 팀원 리뷰**를 진행하고 `main`에 직접 푸시하지 않습니다.
- `.env`, API 인증키, 생성된 `site/` 파일과 개인 환경 파일은 올리지 않습니다.
- GitHub Pages는 **정적 사이트**입니다. GitHub Pages의 갱신 버튼은 로컬 Python 서버처럼 `POST /refresh`로 즉시 서울시 API를 다시 수집할 수 없습니다.
- GitHub Actions 자동 배포를 쓰려면 저장소 관리자가 **Settings → Secrets and variables → Actions**에 `SEOUL_API_KEY`를 등록하고, **Settings → Pages**에서 GitHub Actions를 배포 소스로 선택해야 합니다. 예약 작업은 기본 브랜치와 GitHub 스케줄 지연의 영향을 받습니다.
- 로컬의 수동 갱신 서버는 `127.0.0.1`에만 바인딩된 **개발용 서버**입니다. 인터넷 공개 서비스로 그대로 배포하지 마세요.

## 8. 문제 해결

| 증상 | 확인할 내용 |
|---|---|
| `can't open file src/live_server.py` | 현재 폴더가 프로젝트 최상위인지, **웹 통합 버전**인지 확인 |
| `No module named 'requests'` | `python -m pip install -r requirements.txt` 실행 |
| `SEOUL_API_KEY가 설정되지 않았습니다` | 서버를 실행하는 **같은 PowerShell**에 인증키 설정 |
| 포트 8000 사용 중 | 기존 서버 터미널에서 `Ctrl+C` 후 다시 실행 |
| 버튼이 실시간 조회하지 않음 | `site/index.html` 직접 열기가 아닌 **http://127.0.0.1:8000**으로 접속했는지 확인 |
| 전체 현황에 `—` 표시 | `python src/diagnose_missing.py`로 항목 누락 확인, 원본 API도 대조 |
| `점검중` 표시 | PM10 원본 `PM10_INDEX` 확인. 실제 원본 상태면 정상 표시 |
| 화면 값이 바뀌지 않음 | 갱신 완료 여부와 `페이지 생성 시각`, `인구/기상 관측 시각` 비교 |

---

**핵심 실행 명령어:** `python src/main.py` → `python src/live_server.py` → **http://127.0.0.1:8000** 접속.
