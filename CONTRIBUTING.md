# 팀원용 GitHub 작업 안내

최신 `main`을 기준으로 작업 브랜치를 만들고, PR에서 변경 내용과 테스트 결과를 공유합니다.

## 시작하기

새로 내려받는 경우 아래 명령을 실행합니다. 기존 작업 폴더가 있으면 그 폴더를 사용합니다.

```powershell
git clone https://github.com/Ginaeyo/Seoul-Real-Time-Urban-Data.git
Set-Location Seoul-Real-Time-Urban-Data
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## 브랜치 준비

먼저 `git status --short --branch`로 작업 중인 변경이 있는지 확인합니다. 변경을 저장한 뒤 최신 `main`에서 새 브랜치를 만듭니다.

```powershell
git switch main
git pull --ff-only origin main
git switch -c feature/my-task
```

기존 작업 브랜치에 최신 `main`을 반영하려면 해당 브랜치에서 `git fetch origin` 후 `git merge origin/main`을 실행합니다. 충돌이 생기면 관련 팀원과 변경 의도를 확인합니다.

## 실행과 테스트

```powershell
.\run.cmd
Start-Process .\site\index.html
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
```

`run.cmd`는 HTML과 JSON 스냅샷을 생성합니다. 키 없이 빌드하면 샘플 데이터로 화면을 확인할 수 있습니다. 실제 API와 로컬 갱신 버튼을 확인하는 방법은 [README](README.md)를 참고하세요.

데이터 공급자의 `get_data(Place) -> UrbanData` 계약과 `MainApp`의 의존성 주입 구조를 유지합니다. 화면 표시나 데이터 형식이 바뀌면 관련 테스트도 갱신합니다. API 테스트에는 가짜 응답이나 샘플을 사용합니다.

## 커밋과 PR

```powershell
git status --short
git diff
git add -- <변경한-파일>
git diff --cached --check
git diff --cached
git commit -m "docs: 웹 대시보드 실행 안내 갱신"
git push -u origin feature/my-task
```

`<변경한-파일>`과 브랜치 이름을 실제 값으로 바꿉니다. 생성된 `site/`, `.venv/`, 개인 설정 및 API 인증 정보는 커밋에서 제외합니다.

1. GitHub에서 `main`을 base로, 작업 브랜치를 compare로 선택해 PR을 만듭니다.
2. 변경 내용과 테스트 결과를 적고 팀원에게 리뷰를 요청합니다.
3. 리뷰와 `Python tests` 결과를 확인한 뒤 병합합니다.

## GitHub Pages 배포

- 저장소의 **Settings → Pages → Source**에서 **GitHub Actions**를 선택합니다.
- **Settings → Secrets and variables → Actions**에 `SEOUL_API_KEY`를 repository secret으로 등록합니다.
- 수동 배포가 필요하면 **Actions → Deploy dashboard to GitHub Pages → Run workflow**에서 `main`을 선택합니다.
- 배포 뒤 사이트와 `data.json`에서 지역 수, 페이지 생성 시각, 데이터 출처를 확인합니다. 워크플로는 10분 간격으로 실행을 예약하며 GitHub에서 실행이 지연될 수 있습니다.

## 발표 자료

담당 기능, 클래스 관계, SOLID 적용 예시, 테스트 결과 및 실행 화면을 정리합니다. 팀에서 사용하는 발표 템플릿에 맞춰 내용을 옮깁니다.
