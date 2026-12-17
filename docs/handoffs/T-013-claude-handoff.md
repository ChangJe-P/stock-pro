# T-013 Claude 인수인계 — 사용자별 관심 종목·저장 일봉 차트

- 작업: T-013 사용자별 관심 종목과 저장된 실제 일봉 차트
- 브랜치: `codex/charts` (base: origin/dev 67cf1b4). push·PR·병합 없음.
- 구현: Codex 명세(`docs/tasks/T-013-watchlist-daily-chart.md`)·프롬프트·`skills/daily-price-chart/SKILL.md` 준수.

## 변경 파일 전체 목록

| 파일 | 내용 |
|---|---|
| `backend/trading/models.py` | 신규 `WatchlistEntry`(owner FK, ticker, created_at, (owner,ticker) 유일 제약) |
| `backend/trading/migrations/0003_watchlist_entry.py` | 신규 테이블 `watchlist_entries` CreateModel + 유일 제약(기존 테이블 무변경) |
| `backend/trading/chart.py` | **신규** — 검증된 저장 일봉 로딩(`verified_rows`)·등락 요약(`latest_change`)·SVG 좌표 계산(`build_chart`) |
| `backend/trading/watchlist.py` | **신규** — 사용자별 관심 종목 조회/추가/삭제(입력 검증·중복·30 한도·소유권 404) |
| `backend/trading/views.py` | `watchlist_view`/`watchlist_add`/`watchlist_remove`/`stock_detail` 추가, import에 chart·watchlist |
| `backend/jumong/urls.py` | `/watchlist`, `/watchlist/add`, `/watchlist/<id>/remove`, `/stocks/<ticker>` |
| `backend/jumong/settings.py` | `django.contrib.humanize` 추가(내장 앱, 천단위 표기용. 새 패키지 아님) |
| `backend/templates/trading/base.html` | 공통 nav에 `관심 종목` 링크(aria-current) |
| `backend/templates/trading/dashboard.html` | 보유 종목·최근 주문 종목 코드 → `/stocks/<ticker>` 링크 |
| `backend/templates/trading/watchlist.html` | **신규** — 추가 form(CSRF)·목록·빈 상태·오류 안내 |
| `backend/templates/trading/stock_detail.html` | **신규** — 서버 렌더링 SVG 캔들/거래량 + 접근 가능한 OHLCV 표 |
| `backend/trading/static/trading/dashboard.css` | 차트·관심 종목 스타일(기존 토큰 재사용, 새 라이브러리·CDN 없음) |
| `backend/trading/test_watchlist.py` | **신규** — T-013 테스트(약 30건) |
| `docs/handoffs/T-013-claude-handoff.md` | 본 문서 |

## 완료 기준별 구현 위치

1. **사용자별 관심 종목(최대 30, 타인 404)** — `watchlist.py`(`add_to_watchlist`/`remove_from_watchlist`/`list_watchlist`), 모델 유일 제약, `views.watchlist_*`, `watchlist.html`. 6자리 검증·중복 무생성·30 한도·소유권 404·PRG 303·CSRF.
2. **저장 데이터만 읽는 조회(GET 무쓰기·외부 미호출)** — `chart.verified_rows`가 승인된 수집 실행 연결 행만 반환. 뷰는 `@require_http_methods(["GET"])`, 서비스는 `DailyPrice`/`MarketDataCollectionRun`만 읽고 `fetch_ohlcv`·`collect_*`를 호출하지 않음. 테스트에서 `fetch_ohlcv`를 호출 시 실패하도록 패치해 미호출 검증.
3. **최대 120행 OHLC·거래량 SVG + 동등 표** — `chart.build_chart`(좌표·축), `stock_detail.html`(SVG `<title>/<desc>`·캔들·거래량·OHLCV 표). 기준일·단위·출처·수집 시각 표시, 0/1행·보합·0거래량 안전.
4. **기존 화면 유지·연결** — base.html nav 6번째 항목 추가, dashboard 종목 링크. 기존 5화면·로그인·가상계좌·주문·손익은 기존 테스트로 회귀 확인(전체 통과).

## 데이터 출처 판별과 제외된 행 처리

`chart.verified_rows(ticker)`:
- `DailyPrice`에서 `ticker` 일치·`adjusted=False`·`data_source="pykrx"` 행만 후보로 조회(거래일 오름차순).
- 후보 행의 `collection_run_id`가 `MarketDataCollectionRun`에 **존재**하고, 그 실행의 `ticker`·`data_source`가 일치하며 `status`가 `success`/`partial`이고, 행의 `trade_date`가 실행 `from_date`~`to_date` 안에 있을 때만 신뢰.
- 위 조건을 벗어나는 행(실행 기록 없음·종목/출처 불일치·status failed·기간 밖·adjusted·타 출처)은 **차트·등락 계산에서 제외**하고 원본 행은 수정·삭제하지 않음. 이로써 legacy 테스트 시드(`collection_run_id="seed"`, 매칭 실행 없음)가 실제 일봉처럼 표시되지 않음.
- 최신 저장 거래일 기준 최대 120행(`rows[-120:]`). 등락률은 직전 **저장** 거래일 종가 대비이며 두 날짜를 함께 표시. 행 1개면 `계산 불가`.

## 사용자 격리·GET 무쓰기 근거

- 관심 종목 조회·추가·삭제는 항상 `owner=request.user`로 필터. 타인·없는 `entry_id`는 `ApiError(404)` → 뷰에서 `Http404`(존재 비노출). DB `(owner,ticker)` 유일 제약으로 중복 차단.
- `/stocks/<ticker>`와 `/watchlist` GET은 `require_http_methods(["GET"])`이며 서비스가 읽기 쿼리만 수행. POST만 CSRF 보호·로그인·소유권 적용. 가격 GET은 모든 로그인 사용자 공용, 관심 목록·변경은 사용자별.

## 실행한 명령과 실제 결과 (자동 테스트)

대상 프로젝트 명시(`-p stock-pro-study`), 테스트는 Django 테스트 DB 사용. 학습 DB 시드·reset·볼륨 삭제 없음.

```
docker compose -p stock-pro-study up -d --build web        # web 재빌드·기동(정상)
docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run
  → No changes detected
docker compose -p stock-pro-study exec -T web python manage.py test trading
  → Ran 131 tests ... OK  (신규 T-013 테스트 포함 전부 통과)
docker compose -p stock-pro-study exec -T web python manage.py check
  → System check identified no issues (0 silenced).
git add -A && git diff --cached --check
  → 공백/충돌 마커 문제 없음(종료 0). CRLF 경고만(기존 저장소 관례, Windows).
```

신규 테스트 커버리지(`test_watchlist.py`): 검증행 0/1/다수·오름차순, 실행기록 없음/종목 불일치/status failed/partial/기간 밖/adjusted/타 출처 제외, 보합·0거래량 무0나눗셈, 좌표 가격대 내, 날짜 공백(없는 거래일 미생성), 120 한도; 관심 종목 6자리·저장데이터 필요·중복 무생성·30 한도·A/B 격리·타인 ID 404; 뷰 비로그인 리다이렉트·CSRF 403·추가 PRG·타인 제거 404·종목 코드 404·검증행만 표시·GET 무쓰기/외부 미호출.

## 브라우저 수동 확인 (자동 테스트와 구분)

- 방법: 학습 DB 보호를 위해 Google 로그인을 구동하지 않고, 임시 미리보기 사용자+세션만 생성해 읽기 전용 화면을 확인한 뒤 **삭제**했다. 가격·계좌·주문·원장은 생성·변경하지 않았고, 확인 후 `daily_prices=4, runs=1, accounts=1, orders=1`로 변경 없음을 확인했다. (일봉 재수집·가상 매수·수동 체결은 실행하지 않음.)
- 확인 화면/폭: `/stocks/005930`(학습 DB의 실제 저장 4행, 2024-01-02~05), `/watchlist`, `/` 를 **1440·1024·768·375px**에서 확인.
  - 종목 상세: 캔들(상승 빨강·하락 파랑·보합 중립)+거래량 막대+가격축 라벨, 기준일/종가/보합 0원(0.00%, 직전 저장 거래일 대비)/출처·수집 시각·단위 표기, OHLCV 표 오름차순. SVG가 375px까지 width:100%로 축소되어 축·값 가독.
  - 관심 종목: 추가 form·help·목록행(마지막 저장 거래일·종가·등락·출처·수집 시각·제거)·`table.stack` 모바일 스택.
  - 대시보드: 신규 `관심 종목` nav 항목 노출, 기존 화면 정상.

## 가정·제한·미해결

- 종목명·검색 추천·실시간 시세는 범위 밖(명세대로 코드만 표기). 종목명 데이터 없음.
- 미리보기 사용자는 가상계좌가 없어 대시보드의 보유 종목→상세 링크는 브라우저에서 데이터로 직접 확인하지 못함. 해당 링크 변경은 템플릿 컴파일·자동 테스트(전체 통과)로 확인.
- 차트 SVG는 고정 viewBox 좌표(픽셀 테스트 미고정, CSS로 반응형). 이동평균·지표·줌·범위 선택은 범위 밖.
- 마이그레이션 `0003`은 web 기동 시 학습 DB에 자동 적용되어 빈 `watchlist_entries` 테이블이 생성됨(기존 데이터 무변경).
- 비밀값·전체 연결 문자열 미기록.

## Codex 리뷰 P1 수정 (reviewed_head 3c2282f → 수정)

`docs/reviews/T-013-codex-review.md`의 P1 두 건을 수정했다.

### P1-1 — 기존 브라우저에서 차트 CSS 미갱신(색상·심지 사라짐)

- 원인: HTML이 고정된 정적 URL(`dashboard.css`)을 참조해, 이전 CSS를 캐시한 브라우저가 `.cnd-*` 규칙이 없는 구버전을 계속 사용 → 캔들 fill 검정, 심지 stroke none.
- 수정: 정적 URL에 파일 mtime 버전을 붙이는 템플릿 태그 추가(새 패키지·CDN 없음, Django 내장+stdlib).
  - 신규 `backend/trading/templatetags/static_version.py`(`static_v`), `backend/trading/templatetags/__init__.py`.
  - `backend/templates/trading/base.html`: `{% load static_version %}`, stylesheet를 `{% static_v 'trading/dashboard.css' %}`로 변경. CSS가 바뀌면(재빌드 시 mtime 변경) `?v=` 값이 달라져 기존 브라우저가 새 파일을 받는다.
- 검증(이전 CSS를 캐시한 **동일 브라우저 세션**에서): stylesheet가 `dashboard.css?v=1797472868`로 바뀌고, 캔들 computed `fill`이 `rgb(195,20,27)`(상승 빨강)·`rgb(20,87,180)`(하락 파랑), 심지 stroke `rgb(195,20,27)`, 거래량 fill `rgb(195,20,27)`로 적용됨을 `getComputedStyle`로 확인(검정 아님).

### P1-2 — `전일`이 실제 비교 기준(`직전 저장 거래일`)과 다름

- 수정: `backend/templates/trading/watchlist.html`의 `전일(날짜) 종가 대비` → `직전 저장 거래일(날짜) 종가 대비`. (종목 상세는 기존부터 `직전 저장 거래일` 사용, 템플릿 전체에 `전일` 문구 없음을 확인.)

### 추가 회귀 테스트(`backend/trading/test_watchlist.py`)

- `test_watchlist_wording_uses_stored_trading_day` / `test_stock_detail_wording_uses_stored_trading_day`: 저장 거래일 28일 간격에도 `직전 저장 거래일`을 표기하고 `전일`을 표기하지 않음.
- `test_stylesheet_url_is_cache_busted`: 렌더링된 페이지의 stylesheet URL에 `dashboard.css?v=` 포함.

### P1 수정 후 재검증 명령·결과

```
docker compose -p stock-pro-study up -d --build web                               # 정상(templatetag·CSS 반영 재빌드)
docker compose -p stock-pro-study exec -T web python manage.py test trading       # Ran 134 tests ... OK (신규 3건 포함)
docker compose -p stock-pro-study exec -T web python manage.py check              # no issues (0 silenced)
docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run  # No changes detected
git diff --cached --check                                                         # 공백 문제 없음(종료 0)
```

- 학습 DB 무변경 재확인: 수정·검증 후 `daily_prices=4, runs=1, accounts=1, orders=1, watchlist=0`. P1-1 브라우저 확인에 쓴 임시 미리보기 사용자·세션은 삭제했고 가격·계좌·주문·원장은 생성·변경하지 않음.
- 미검증: P1-2 문구의 다중 폭(1440/1024/768/375) 브라우저 재확인은 하지 않음(템플릿 문자열 변경이라 자동 테스트로 검증). P1-1은 데스크톱 폭에서 computed style로 확인.

## 커밋

- `4b4aaf2` feat(watchlist): 관심 종목 모델·migration과 일봉 검증·차트 서비스
- `0231ee4` feat(watchlist): 관심 종목·종목 상세 화면과 공통 연결
- `3c2282f` test(watchlist): T-013 테스트와 인수인계
- `f0f3c4f` fix(watchlist): T-013 리뷰 P1 — 차트 CSS 캐시 무효화와 비교 기준 문구
