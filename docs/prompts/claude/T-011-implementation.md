# Claude Code 구현 요청: T-011 사용자별 가상투자 화면 흐름

`codex/ui-flow` 브랜치에서만 구현해. push, PR 생성, 병합은 하지 마.

## 먼저 읽을 것

아래를 순서대로 읽어. 충돌하면 `docs/tasks/T-011-user-virtual-trading-ui-flow.md`와 설계 문서를 우선해.

1. `AGENTS.md`
2. `docs/PROJECT_SPEC.md`
3. `docs/ENVIRONMENT.md`
4. `docs/UI-DESIGN-REFERENCE.md`
5. `docs/superpowers/specs/2026-11-13-user-virtual-trading-ui-flow-design.md`
6. `docs/superpowers/plans/2026-11-13-user-virtual-trading-ui-flow.md`
7. `docs/tasks/T-004-virtual-order-execution.md`
8. `docs/tasks/T-009-finance-ui-refresh.md`
9. `docs/tasks/T-010-google-auth-user-accounts.md`
10. `docs/tasks/T-011-user-virtual-trading-ui-flow.md`
11. `skills/user-owned-virtual-account/SKILL.md`
12. `skills/virtual-order-execution/SKILL.md`
13. `skills/django-finance-ui/SKILL.md`
14. `C:\Users\박창제\.claude\skills\ui-ux-pro-max\SKILL.md`
15. `C:\Users\박창제\.claude\skills\frontend-design\SKILL.md`

화면 구성이나 실제 데이터의 표시 기준이 불명확하면 추측하지 말고 Codex에 질문해.

## 구현할 것

1. 로그인 사용자의 공통 navigation을 대시보드(`/`), 가상 매수(`/trade`), 주문·거래 내역(`/orders`), 데이터 준비(`/setup`), 내 계정(`/account`)으로 만든다. 실제 화면만 연결하고 현재 페이지를 `aria-current="page"`로 표시한다.
2. `/trade`에 가상 매수 form을 만든다. 계좌 없는 사용자는 `/setup` 안내만 보며, 계좌가 있는 사용자는 종목 코드·수량·결정 거래일을 입력한다. CSRF POST에서 기존 `orders.create_order(request.user, ...)`만 호출하고 성공 시 303으로 `/orders?created=<id>`로 이동한다.
3. `/orders`는 현재 사용자 주문만 최신순으로 보여 준다. pending 주문에만 명시적 가상 체결 POST를 두고 기존 `orders.execute_order(request.user, order_id)`를 한 번 호출한다. 체결은 자동이 아니고 다음 저장 거래일 시가 규칙을 바꾸면 안 된다.
4. `/account`은 현재 로그인 이메일, 내 가상계좌 정책/현금, 최근 내 현금 원장 최대 20건만 읽기 전용으로 표시한다.
5. 현재 Django Template·정적 CSS를 확장해 금융 정보의 밀도와 모바일 가독성을 높인다. 밝은 T-009 디자인 토큰, 한국어 텍스트 navigation, 실제 데이터/빈 상태 원칙을 유지한다.

## 절대 하지 말 것

- 실제 계좌, 실제 돈, 결제, 실주문, 자동매매, 매도, 주문 취소·수정, 자동 체결
- pykrx 수집·KRX 권한·OAuth 설정·`.env`·Google/KRX 비밀값을 읽거나 바꾸거나 출력하는 일
- JSON API·주문 계산·DB schema·migration·dependency·Docker Compose 변경
- JavaScript, 새 frontend framework, CSS/icon library, CDN, 외부 글꼴·이미지, 가짜 차트·시세·탭
- 타 사용자 계좌·원장·주문을 조회하거나 표시하는 전역 쿼리

## 테스트 우선 순서

먼저 실패하는 테스트를 추가해. 최소한 다음을 검증해.

- 로그인/비로그인 화면 접근과 다섯 navigation 주소
- `/trade` GET 읽기 전용, 계좌 없는 사용자 안내, 유효 POST의 사용자 소유 pending 주문 생성과 303, 잘못된 입력·저장 일봉 부재의 안전한 오류
- `/orders`의 A/B 사용자 격리, 타인 주문 체결 404, pending만 체결 버튼 표시, 다음 저장 거래일 시가 체결, 가격 없을 때 pending 유지, 외부 수집 미호출
- `/account`의 사용자별 계좌·원장 표시, 계좌 없음 안내, GET 읽기 전용
- HTML form의 CSRF 보호와 기존 JSON API 계약·T-010 접근 제어 회귀

마지막에 아래를 실행하고 실제 결과를 인수인계에 기록해.

```powershell
docker compose up -d --build web
docker compose exec web python manage.py test trading
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
git diff --check origin/dev...HEAD
```

브라우저에서는 로그인한 상태로 `/`, `/trade`, `/orders`, `/setup`, `/account`을 1440px·1024px·768px·375px에서 확인해. 화면 확인을 위해 실제 pykrx 수집이나 실제 돈과 관련된 행동을 하지 마.

## 인수인계

`docs/handoffs/T-011-claude-handoff.md`에 변경 파일, 완료 기준별 근거, 실행한 명령과 결과, 자동/수동 확인 구분, 가정·제한·미해결 항목을 남겨. 비밀값·OAuth code/state·KRX 자격증명·전체 연결 문자열은 쓰지 마. 완료 뒤 커밋 해시와 인수인계 경로만 Codex에 보고해.
