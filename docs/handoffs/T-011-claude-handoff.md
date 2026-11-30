---
task_id: T-011
title: 사용자별 가상투자 화면 흐름
branch: codex/ui-flow
base: dev
owner: Claude Code
reviewer: Codex
---

# T-011 인수인계

로그인 사용자별 가상투자 화면(대시보드·가상 매수·주문/거래 내역·데이터 준비·내 계정)을 Django
Template과 기존 정적 CSS로 연결했다. 모든 계좌·현금·주문·손익은 가상이며 실제 증권계좌·실제
돈·결제·실주문·자동매매 경로는 추가하지 않았다. 서비스 함수(`orders`·`accounts`·`ownership`)는
기존 구현을 `request.user`로만 재사용했고, 모델·migration·의존성·Docker·JSON API는 바꾸지 않았다.

## 변경·생성 파일과 완료 기준별 구현 위치

| 파일 | 상태 | 역할 / 완료 기준 |
|---|---|---|
| `backend/templates/trading/base.html` | 신규 | 공통 shell: 5개 실화면 navigation(`aria-current="page"`), 로그인 이메일, CSRF POST 로그아웃. 완료기준 1 |
| `backend/templates/trading/dashboard.html` | 수정 | base 상속으로 전환(중복 header 제거), 대시보드만 읽기 전용이라고 표기 |
| `backend/templates/trading/setup.html` | 수정 | base 상속, 학습 3단계 마지막을 `가상 매수·체결`로 바꾸고 `/trade`·`/orders` 연결 |
| `backend/templates/trading/trade.html` | 신규 | 계좌 없으면 `/setup` 안내, 있으면 매수 form(fieldset·label·helper·inline error). 완료기준 2 |
| `backend/templates/trading/orders.html` | 신규 | 내 주문 최신순 표, `pending`에만 체결 form, 상태 한글 문구. 완료기준 3 |
| `backend/templates/trading/account.html` | 신규 | 로그인 이메일·정책·현금·최근 원장(≤20) 읽기 전용. 완료기준 4 |
| `backend/trading/forms.py` | 신규 | `VirtualBuyOrderForm`(ticker 6자리·quantity≥1·ISO 날짜) 입력 검증만 |
| `backend/trading/views.py` | 수정 | `trade`·`orders_history`·`trade_order_execute`·`account_view` 추가, dashboard/setup에 `active_nav` |
| `backend/jumong/urls.py` | 수정 | `trade`·`orders_history`·`trade_order_execute`·`account_view` 라우트 |
| `backend/trading/static/trading/dashboard.css` | 수정 | fieldset·field-error·inline-form·넓은 주문표 처리(토큰·밝은 테마 유지) |
| `backend/trading/tests.py` | 수정 | T-011 테스트 5개 class + setup 회귀 테스트 갱신 |

## 요청(검토 대응) 반영

- **P1 — 전체 테스트 통과**: `UiRefreshRenderTests.test_setup_has_common_nav_and_flow`가 옛
  문구(`대시보드 확인`) 대신 새 3단계(`가상 매수·체결`)와 `/trade`·`/orders` 링크를 검증하도록
  갱신했다. 전체 `trading` 테스트 103개가 통과한다.
- **P2 — 성공 안내 검증**: `/orders`의 `created`·`executed` query parameter는 **정수로 변환되고
  현재 사용자의 조회된 주문 ID에 포함될 때만** 안내를 표시한다(`views._own_order_id`). 임의 ID·
  잘못된 형식·타인 주문 ID에는 안내가 뜨지 않는다. 회귀 테스트
  `test_created_banner_only_for_own_integer_order`·`test_executed_banner_only_for_own_integer_order`를
  추가했다.

## 자동 테스트 (Docker web, PostgreSQL)

각 단계 전 `docker compose up -d --build web`로 새 이미지를 만들었다.

| 명령 | 결과 |
|---|---|
| `python manage.py test trading` | `Ran 103 tests ... OK` |
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `git diff --check` (작업 트리) | 공백 오류 없음 |

T-011 신규 테스트가 확인하는 것:
- **공통 navigation**: 로그인 시 `/`·`/trade`·`/orders`·`/setup`·`/account` 200, 5개 href 노출,
  현재 화면만 `aria-current="page"`. 비로그인 `/trade`·`/orders`·`/account`은 `/login/`으로 302.
- **매수 form PRG**: 계좌 없는 사용자는 form 없이 안내만. 유효 POST는 본인 pending 주문 1건 생성 후
  303 `/orders?created=<id>`. 잘못된 입력·결정일 저장 일봉 부재는 주문 생성 없이 안전한 한글 오류,
  입력값 유지.
- **주문·체결**: A/B 주문 격리, 타인 주문 ID 체결은 존재를 밝히지 않고 404, `pending`에만 체결
  form, 저장된 다음 거래일 시가로 체결, 다음 거래일 시가 미저장이면 pending 유지. 체결 테스트는
  `fetch_ohlcv`를 `AssertionError`로 패치해 외부 수집 미호출을 보장.
- **내 계정**: 계좌 없음 안내, 본인 계좌·원장만 표시, 사용자 간 원장 격리, GET이 아무 것도 쓰지 않음.
- **CSRF**: `Client(enforce_csrf_checks=True)`로 토큰 없는 `/trade`·`/orders/<id>/execute` POST가 403,
  주문 미생성·미체결.

## 수동 화면 확인 (자동 테스트와 별도)

현재 로컬에는 Google OAuth 설정이 존재하지만, T-011 작업에서는 실제 Google 로그인 흐름을 다시
실행하지 않았다. 반응형 화면 검증은 실제 로그인 대신 컨테이너에서 만든 데모 전용 테스트 사용자
(`demo@example.com`, 실제 자격증명 아님)와 데모 세션으로 `http://localhost:3000`에서 4개 폭을 눈으로
확인한 뒤, 데모 사용자·주문·일봉·세션을 모두 삭제했다. 실제 pykrx 수집이나 실제 돈 관련 행동은 하지
않았다. OAuth Client ID·Secret·값의 길이·마스킹값은 이 문서에 기록하지 않는다.

| 폭 | 확인 내용 | 결과 |
|---|---|---|
| 1440px | 대시보드 3열 그리드, `/orders` 넓은 표, `/trade` form, `/account` | 정상, 가로 스크롤 없음 |
| 1024px | 대시보드 단일 열 전환, navigation 한 줄 | 정상 |
| 768px | `/orders` 표가 label+값 stacked로 전환 | 정상, 가로 스크롤 비의존 |
| 375px | navigation 줄바꿈, 표 stacked, 44px 입력·버튼 | 정상 |

폭별로 추가 확인한 것: `created=<본인 pending id>`는 생성 안내 표시, `created=999999`는 **안내 미표시**
(P2 수정 육안 확인). 체결 완료 주문은 체결일·기준 시가·가상 체결가·수수료·체결 금액을 저장 값으로
표시하고 체결 버튼이 없으며, pending 주문만 체결 버튼을 보였다.

**제한 사항(T-011에서 재검증하지 않음)**: 로컬 Google OAuth 설정은 존재하지만, 실제 Google 로그인
흐름은 이번 작업에서 다시 실행하지 않았다(화면 검증은 위의 데모 세션으로 수행). 실제 KRX/pykrx
네트워크 수집 성공도 이번 범위에서 확인하지 않았다 — 저장된 일봉 읽기와 권한 경계만 테스트했다.

## 범위·절차 준수

- 실제 돈·실제 증권계좌·실주문·결제·자동매매·매도·주문 취소/수정·자동 체결·외부 자동 수집을
  만들지 않았다. 체결은 기존 `orders.execute_order`를 사용자가 명시적으로 눌렀을 때만 한 번 호출한다.
- 모델·migration·의존성·Docker Compose·환경변수·JSON API 계약을 바꾸지 않았다.
- OAuth·KRX·DB 비밀값·연결 문자열을 읽거나 표시하거나 기록하지 않았다.
- push·PR·병합은 하지 않았다. 논리적 커밋만 남겼다(아래 커밋 해시는 최종 보고에 기록).
