---
task_id: T-013
branch: codex/charts
base: dev (67cf1b4)
reviewed_head: c55b007
reviewed_at: 2026-12-17
status: approved
---

# T-013 Codex 구현 검토

아래 첫 검토는 `3c2282f` 기준의 발견 사항이다. 문서 끝의 재검증에서 수정본 `c55b007`의 최종 판정을 기록한다.

## 검토 범위

`docs/handoffs/T-013-claude-handoff.md`, `docs/tasks/T-013-watchlist-daily-chart.md`, `skills/daily-price-chart/SKILL.md`, `dev...HEAD` 변경 파일과 실제 학습 환경의 종목 상세 화면을 대조했다. Claude 구현분은 `474bc77..HEAD`의 서비스·UI·migration·테스트·인수인계 14개 파일이다. `.env`, 기존 일봉·계좌·주문·원장 모델, Compose, 기존 JSON API 계약은 변경하지 않았다. 이 검토에서는 서비스 코드를 수정하지 않는다.

## Codex가 독립 실행한 결과

| 검사 | 결과 |
|---|---|
| `git diff --check dev...HEAD` | 통과, 공백 오류 없음 |
| `docker compose -p stock-pro-study exec -T web python manage.py test trading` | Django 테스트 DB에서 **131개 통과**, exit 0. 출력 중 `pykrx 조회 실패`는 기존 실패 경로 테스트 로그이며 전체 결과는 `OK`다. 실제 pykrx 재수집을 뜻하지 않는다. |
| `docker compose -p stock-pro-study exec -T web python manage.py check` | `System check identified no issues (0 silenced)`, exit 0 |
| `docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run` | `No changes detected`, exit 0 |
| 활성 Compose·학습 DB 읽기 | `stock-pro-study`의 db healthy·web running. 읽기 전용 건수 확인은 사용자 1, 계좌 1, 가상 주문 1, 원장 2, 일봉 4, 수집 실행 1, 관심 종목 0이었다. T-012 학습 흐름의 기존 계좌·주문·가격 건수는 유지됐다. |
| Chrome 실제 화면 | 로그인 세션에서 `GET /stocks/005930`이 200으로 표시되고, 2024-01-02~05 저장 일봉 4행, 출처 pykrx, 비조정·수집 시각·OHLCV 표가 보였다. 이 검토에서는 관심 종목을 실제 학습 DB에 추가/삭제하지 않았다. |

Claude 인수인계의 1440·1024·768·375px 수동 확인은 **Claude의 기록**이다. Codex는 이번에 Chrome 데스크톱 화면만 직접 확인했다. 브라우저의 기존 Google 로그인 세션을 사용했으며 OAuth 전체 로그인 절차나 실제 KRX 네트워크 요청은 다시 실행하지 않았다.

## 요구사항별 판정

| 완료 기준 | 판정 | 근거 |
|---|---|---|
| 로그인 사용자별 관심 종목·30개 한도·타인 404 | 코드·자동 테스트 충족 | `WatchlistEntry` 유일 제약, `watchlist.py` 소유자 필터, 303/CSRF/격리 테스트. 실제 학습 DB에서 추가·제거는 이번에 미실행. |
| 승인된 수집 실행에 연결된 비조정 pykrx 일봉만 조회 | 충족 | `chart.verified_rows`가 행의 수집 실행 ID, 종목, 기간, 출처, 상태를 대조하고 연결 없는 seed 행을 제외. 관련 테스트와 실제 4행 표시 확인. |
| 최대 120행 SVG·동등 표·기준 시각·단위 | **부분 충족** | 계산·표·출처 문구와 0/1행·보합·0거래량 테스트는 확인. 그러나 실제 Chrome에서 이전 CSS가 적용되어 캔들·거래량이 검은색으로 보임(P1). |
| 기존 로그인·가상 거래·손익 유지 | 자동 테스트 충족 | 전체 131개 통과, 기존 서비스 계산 코드·JSON API 변경 없음. 실제 주문을 이번에 다시 만들거나 체결하지 않음. |
| 인수인계와 검증 결과 | 부분 충족 | 실행 명령·결과·수동 확인 제한은 기록. 커밋 후 인수인계의 `커밋` 절은 실제 해시로 갱신되지 않음(P2). |

## 발견 사항

### P1 — 기존 브라우저에서 차트 CSS가 갱신되지 않아 색상과 선이 사라짐

- 위치: `backend/templates/trading/base.html:7`, `backend/trading/static/trading/dashboard.css:161-170`.
- Chrome의 실제 `/stocks/005930`에서 네 캔들의 `getComputedStyle(...).fill`은 모두 `rgb(0, 0, 0)`, 심지 선의 stroke는 `none`이었다. 브라우저가 읽은 stylesheet에는 `.cnd-positive` 규칙이 없었다. 일반 새로고침과 강제 새로고침 시도 뒤에도 같은 상태였다.
- 반면 컨테이너의 CSS 파일과 호스트의 `GET /static/trading/dashboard.css` 응답에는 새 `.cnd-positive` 규칙이 있었다. HTML은 기존과 같은 정적 URL을 참조한다. **새 코드가 제공되더라도 이전 CSS를 보유한 브라우저에서는 깨진 차트가 노출되는 재현 사례**다.
- 최소 수정: CSS가 바뀔 때 정적 자산 URL 또는 캐시 정책이 갱신되도록 하고, 기존 브라우저 세션에서 새 차트를 열어 상승 빨강·하락 파랑·심지·거래량의 실제 computed style을 확인한다. 새 사용자만의 빈 캐시 확인으로 대체하지 않는다.

### P1 — `전일`은 실제 비교 기준인 `직전 저장 거래일`과 다름

- 위치: `backend/templates/trading/watchlist.html:53`.
- 코드가 계산하는 값은 두 번째로 최근에 **저장된** 거래일의 종가 대비 변화다. 그러나 화면은 `전일(날짜)`이라고 표시한다. 예를 들어 저장 행이 2024-01-02와 2024-01-30만 있으면 28일 간격을 `전일`처럼 설명한다. T-013 명세는 `전일 대비` 표현을 금지하고 두 저장 거래일을 명시하도록 했다.
- 최소 수정: 해당 문구를 `직전 저장 거래일(날짜) 종가 대비`로 바꾸고 날짜 공백이 있는 render 회귀 테스트를 추가한다.

### P2 — 120행 제한 전 전체 후보 행을 메모리로 읽음

- 위치: `backend/trading/chart.py:40-64`, `backend/trading/watchlist.py:28-34`.
- `verified_rows`는 해당 종목의 모든 수집 실행과 모든 후보 일봉을 순회한 뒤 `rows[-120:]`으로 자른다. 관심 종목 목록은 최대 30개 종목에 이를 반복한다. 현재 4행 학습 DB에서는 문제가 없지만 데이터가 누적되면 요청마다 불필요한 행을 읽는다.
- 후속 조정: 최신 순으로 필요한 검증 행을 제한해 읽는 방식이나 동등한 bounded query를 검토한다. 현재 T-013 병합 차단 사유는 아니다.

### P2 — 인수인계 커밋 절 미완성

- 위치: `docs/handoffs/T-013-claude-handoff.md` 끝부분.
- `(아래 커밋 해시는 커밋 후 Codex에 전달.)` 문구만 남아 있다. 구현 커밋 `4b4aaf2`, `0231ee4`, 테스트·인수인계 커밋 `3c2282f`와 실제 브라우저 확인의 한계를 갱신하면 다음 검토가 쉬워진다.

## 판정과 다음 확인

**수정 후 재검증.** 서비스의 데이터·권한·자동 테스트는 대체로 명세에 맞지만, 실제 차트 색상 미적용과 비교 기간 오표기는 사용자에게 잘못된 금융 화면을 보여 주므로 P1이다. Claude Code가 `codex/charts`에서 두 P1을 수정하고 의미 있는 회귀 테스트·인수인계를 갱신한 뒤, Codex가 변경 diff·자동 테스트·기존 브라우저 화면을 다시 확인한다. 이번 검토는 push·PR·병합을 수행하지 않는다.

## P1 수정본 재검증 — `c55b007`

Claude 수정 커밋 `f0f3c4f`와 인수인계 커밋 `c55b007`을 `7eaa87f..HEAD` diff와 대조했다. 변경 파일은 공통 템플릿, 관심 종목 템플릿, 정적 URL 버전 태그 2개 파일, 회귀 테스트, 인수인계뿐이다. 서비스 모델·주문·원장·가격 데이터 로직과 `.env`는 변경하지 않았다. 작업 트리는 깨끗했고 `git diff --check dev...HEAD`도 통과했다.

| 이전 발견 | 독립 확인 | 판정 |
|---|---|---|
| P1: 기존 브라우저에서 차트 CSS 미적용 | `base.html`이 `static_v`를 사용해 `dashboard.css?v=1797472868`을 제공한다. 이전에 문제가 있던 동일 Chrome 세션의 `/stocks/005930`에서 실제 저장 일봉 4행을 다시 열어 stylesheet 규칙과 computed style을 확인했다. 상승 캔들·심지는 `rgb(195, 20, 27)`, 하락 캔들·심지는 `rgb(20, 87, 180)`으로 표시됐다. 화면 캡처에서도 두 색과 거래량 막대가 보인다. | 해결 |
| P1: `전일` 비교 기준 오표기 | `watchlist.html`이 `직전 저장 거래일(날짜) 종가 대비`로 변경됐다. 저장 거래일 간격 28일인 관심 종목·종목 상세 렌더링 회귀 테스트가 추가돼 통과했다. 학습 DB의 관심 종목은 0개이므로 관심 종목 행은 실제 브라우저에서 확인하지 않았다. | 해결 |
| P2: 인수인계 커밋 절 미완성 | 구현·수정 커밋 해시와 P1 재검증 결과가 기록됐다. | 해결 |
| P2: 120행 제한 전 전체 후보 읽기 | 수정 범위에 포함되지 않아 남아 있다. 학습 DB의 현재 4행에는 영향이 없으나 데이터가 누적될 때 최적화한다. | 후속 작업 |

Codex가 독립 실행한 명령과 결과:

| 명령 | 결과 |
|---|---|
| `docker compose -p stock-pro-study ps` | db `healthy`, web `running` |
| `docker compose -p stock-pro-study exec -T web python manage.py test trading` | 테스트 DB에서 **134개 통과**, exit 0. 출력의 `pykrx 조회 실패`는 실패 경로 테스트 로그다. |
| `docker compose -p stock-pro-study exec -T web python manage.py check` | 문제 없음, exit 0 |
| `docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run` | `No changes detected`, exit 0 |
| `git diff --check 7eaa87f..HEAD` 및 `git diff --check dev...HEAD` | 공백 오류 없음 |

실제 Google OAuth 재로그인, pykrx 네트워크 재수집, 375px 포함 다중 폭 화면, 관심 종목 추가·삭제의 실 DB 조작은 이번 재검증에서 수행하지 않았다. 자동 테스트와 Claude의 수동 확인 기록을 이 항목의 독립 통과로 확대하지 않는다. 기존 학습 DB의 주문·원장·가격을 이번 검토에서 변경하지 않았다.

**최종 판정: T-013 검증 완료, `dev` 병합 가능.** 이전 P1 두 건은 해결됐고 새 P0·P1은 확인되지 않았다. 남은 P2는 데이터 증가 시 조회 성능 최적화 항목으로 기록하며 현재 4행 학습 환경과 T-013 완료 기준의 병합을 막지 않는다. push·PR·병합은 별도 사용자 요청 전까지 수행하지 않는다.
