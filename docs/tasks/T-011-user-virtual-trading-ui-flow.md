---
id: T-011
title: 사용자별 가상투자 화면 흐름
status: ready_for_claude
branch: codex/ui-flow
base: dev
owner: Claude Code
reviewer: Codex
depends_on: T-009, T-010, T-010-P1
---

# T-011 사용자별 가상투자 화면 흐름

## 목표

로그인한 사용자가 자신의 가상계좌만 기준으로 대시보드, 가상 매수 입력, 주문·거래 내역, 데이터 준비, 내 계정 화면을 오가게 한다. 주문은 기존의 가상 매수 주문만 사용하며, 체결은 **결정 거래일보다 뒤인 첫 저장 거래일 시가**로 사용자가 명시적으로 시도할 때만 처리한다.

## 구현 전 필독

아래를 순서대로 읽고, 충돌하면 이 작업 문서와 설계를 우선한다.

1. `AGENTS.md`
2. `docs/PROJECT_SPEC.md`
3. `docs/ENVIRONMENT.md`
4. `docs/UI-DESIGN-REFERENCE.md`
5. `docs/superpowers/specs/2026-11-13-user-virtual-trading-ui-flow-design.md`
6. `docs/superpowers/plans/2026-11-13-user-virtual-trading-ui-flow.md`
7. `docs/tasks/T-004-virtual-order-execution.md`
8. `docs/tasks/T-009-finance-ui-refresh.md`
9. `docs/tasks/T-010-google-auth-user-accounts.md`
10. `skills/user-owned-virtual-account/SKILL.md`
11. `skills/virtual-order-execution/SKILL.md`
12. `skills/django-finance-ui/SKILL.md`
13. `C:\Users\박창제\.claude\skills\ui-ux-pro-max\SKILL.md`
14. `C:\Users\박창제\.claude\skills\frontend-design\SKILL.md`

현재 브랜치가 `codex/ui-flow`인지 확인한다. 화면 구성·실제 데이터 표시 기준이 불명확하면 코드를 추측해 넓히지 말고 Codex에 질문한다.

## 구현 범위

### 1. 공통 화면 탐색

- 로그인 뒤 공통 header에서 실제 화면 다섯 개만 연결한다: 대시보드(`/`), 가상 매수(`/trade`), 주문·거래 내역(`/orders`), 데이터 준비(`/setup`), 내 계정(`/account`).
- 현재 화면에는 `aria-current="page"`를 지정한다. 로그인 이메일과 기존 POST+CSRF 로그아웃 form을 유지한다.
- `dashboard.html`과 `setup.html`의 중복 header를 공통 Django base template으로 정리해도 된다. 대시보드 자체가 읽기 전용이라는 설명은 유지하되, 서비스 전체가 읽기 전용이라고 표현하지 않는다.

### 2. 가상 매수 입력 `/trade`

- 계좌가 없으면 form 없이 `/setup`의 계좌 시작 안내만 보인다.
- 계좌가 있으면 종목 코드(숫자 6자리), 수량(양의 정수), 결정 거래일(ISO 날짜)을 HTML form으로 받는다.
- form POST는 CSRF 보호를 사용하고 `orders.create_order(request.user, ticker, quantity, decision_trade_date)`를 재사용한다. JSON API를 브라우저에서 호출하거나, 새 가격 수집·외부 요청·현금 예약·체결을 시작하지 않는다.
- 성공하면 303으로 `/orders?created=<현재 사용자 주문 ID>`로 이동한다. 형식 오류와 기존 서비스 오류는 입력 근처에 안전한 한글 설명으로 표시한다.
- 화면에 주문 생성은 가상·대기 상태이며 현금은 즉시 차감되지 않고, 수동 체결은 다음 저장 거래일 시가를 사용한다는 사실을 명확히 표시한다.

### 3. 주문·거래 내역 `/orders`

- 현재 로그인 사용자의 주문만 최신순으로 표시한다. 타인의 주문 ID로 HTML 체결 POST를 보내면 존재 여부를 밝히지 않고 404여야 한다.
- `pending`에만 `저장된 다음 거래일 시가로 가상 체결 시도` form을 보인다. POST는 CSRF 보호를 사용해 `orders.execute_order(request.user, order_id)`를 정확히 한 번 호출한다.
- 다음 거래일 시가가 없을 때는 pending을 유지하고, 현금 부족일 때는 기존 서비스의 거절 상태를 그대로 사용한다. 두 경우 모두 pykrx·HTTP·외부 수집을 시작하지 않는다.
- 상태 문구는 `대기 중 — 다음 거래일 시가 대기`, `가상 체결 완료`, `가상 체결 거절 — 가용 현금 부족`으로 표시한다. 종목·수량·결정일·체결일·기준 시가·가상 체결가·수수료·체결 금액은 실제 저장 값만 표시한다.

### 4. 내 계정 `/account`

- 현재 로그인 이메일, 내 가상계좌 정책 버전, 최초 가상 현금, 가용 현금, 최근 현금 원장 최대 20건만 표시한다.
- 내 계좌가 없으면 `/setup`으로 안내한다. 재설정, 정책·이메일·OAuth 수정, 다른 사용자의 정보 표시 기능은 만들지 않는다.

### 5. 화면·접근성

- Django Template, semantic HTML, 현재 static CSS만 사용한다. JavaScript, 새 framework, CSS/icon library, 외부 CDN·폰트·이미지를 추가하지 않는다.
- T-009의 밝은 금융 화면 토큰과 빨강(상승·이익)/파랑(하락·손실)을 유지한다. 상태 텍스트와 부호를 함께 표시한다.
- label, fieldset, helper text, inline error, table caption/heading/scope, 키보드 focus, 44px 이상의 입력·버튼을 제공한다.
- 1440px, 1024px, 768px, 375px에서 확인한다. 모바일 표는 가로 스크롤에만 의존하지 않는다.

## 엄격한 제외 범위

- 실제 증권계좌·실제 돈·결제·실주문·자동매매·투자 자문
- 매도, 주문 취소·수정, 예약·자동 체결, 차트, 관심종목, 종목 검색, 뉴스, AI 추천, 실시간·장중 가격
- pykrx 수집 로직, KRX 권한, OAuth 설정, `.env`, migration, DB schema, dependency, Docker Compose, JSON API 계약 변경
- 가짜 시세·가짜 차트·준비 중 탭·임의 숫자·외부 디자인의 상표·문구·이미지·정확한 배치 복제

## 완료 기준

1. 다섯 실제 화면이 로그인 사용자에게 공통 navigation으로 연결되고 비로그인은 로그인 화면으로 이동한다.
2. `/trade` GET은 읽기 전용이고, 유효한 POST만 본인의 pending 가상 매수 주문을 만든 뒤 303으로 내역 화면에 이동한다.
3. `/orders`는 현재 사용자 주문만 표시하고 pending 주문만 기존 다음 거래일 시가 규칙으로 수동 가상 체결할 수 있다.
4. `/account`는 현재 사용자 가상계좌·최근 원장만 읽기 전용으로 보이고 계좌 변경 기능은 없다.
5. 모든 HTML POST는 CSRF 보호되고, 타인 주문 체결·외부 수집·계좌/원장 쓰기 오작동이 없다.
6. 화면은 실제 데이터가 없을 때 이유와 다음 행동을 보이며 가짜 데이터·차트·버튼이 없다.
7. 전체 Django 테스트·`check`·migration dry-run·diff check이 통과하고, 반응형 브라우저 확인 결과를 자동 검증과 구분해 기록한다.

## Claude Code 완료 보고

`docs/handoffs/T-011-claude-handoff.md`에 아래를 남긴다.

- 변경·생성 파일 전체 목록과 완료 기준별 구현 위치
- 공통 navigation, 매수 form PRG, 주문·체결, 내 계정 화면의 자동 테스트 결과
- 사용자 A/B 격리, 타인 주문 404, pending 유지, 외부 수집 미호출, GET 읽기 전용·CSRF 근거
- 전체 테스트·check·migration dry-run·diff check 결과
- 1440px·1024px·768px·375px의 수동 화면 확인 범위와 제한 사항
- 실제 돈·실제 계좌·실주문·자동매매·비밀값을 만들거나 기록하지 않았다는 확인

논리적 커밋만 만들고 push, PR 생성, 병합은 하지 않는다.
