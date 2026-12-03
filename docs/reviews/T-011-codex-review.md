---
task_id: T-011
branch: codex/ui-flow
base: origin/dev (1245083)
reviewed_head: 16e0c5f
status: approved
reviewed_at: 2026-11-30
---

# T-011 Codex 검토

## 초기 검토 — 2026-11-16

## 검토 범위

- 작업 명세: `docs/tasks/T-011-user-virtual-trading-ui-flow.md`
- 비교 기준: `origin/dev` (`1245083`)
- 현재 HEAD: `e34fc45` — Codex가 만든 기획 문서 커밋만 존재한다.
- 구현 상태: 서비스 코드 11개 파일이 작업 트리에 수정·생성됐지만 아직 커밋되지 않았다.
- 인수인계: `docs/handoffs/T-011-claude-handoff.md`가 존재하지 않는다.
- 독립 실행: 현재 작업 파일로 Docker `web` 이미지를 다시 만들고 PostgreSQL과 함께 검사했다. 기존 DB 볼륨은 삭제하거나 초기화하지 않았다.

## 변경 대조

- 공통 Django Template navigation과 `/trade`, `/orders`, `/account` 화면이 추가됐다.
- `/trade`는 기존 `orders.create_order(request.user, ...)`를 재사용하고, `/orders`의 수동 체결은 기존 `orders.execute_order(request.user, order_id)`를 재사용한다.
- 주문·계좌 조회는 로그인 사용자 범위 서비스와 ORM 관계를 사용한다. 타인 주문 체결 404, CSRF, GET 읽기 전용, 외부 수집 미호출 테스트가 추가됐다.
- 새 프론트엔드 프레임워크·JavaScript·외부 이미지·실제 증권계좌·실주문·자동매매 경로는 확인되지 않았다.
- migration, 의존성, Compose, 환경변수, JSON API 변경은 없다.

## 독립 실행 결과

| 검사 | 결과 |
|---|---|
| `docker compose up -d --build` | 성공. `db` healthy, `web` 기동 |
| `python manage.py test trading` | **101개 중 1개 실패**. 기존 `UiRefreshRenderTests.test_setup_has_common_nav_and_flow`의 옛 문구 기대값 불일치 |
| T-011 신규 테스트 5개 class | 17개 실행, 모두 통과 |
| `python manage.py check` | 문제 없음 |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `git diff --check`와 신규 파일 후행 공백 검사 | 오류 없음 |
| `GET /health` | HTTP 200, database connected |
| 1440·1024·768·375px 수동 화면 확인 | 미확인. 인수인계가 없어 Claude의 수동 확인 근거도 대조할 수 없음 |

## 완료 기준 대조

| 완료 기준 | 판정 | 근거 |
|---|---|---|
| 다섯 화면과 공통 navigation | 충족 | URL·공통 base template·신규 navigation 테스트 확인 |
| 사용자별 가상 매수 생성과 303 PRG | 충족 | 서비스 재사용과 신규 테스트 통과 확인 |
| 본인 주문만 조회·pending 수동 가상 체결 | 충족 | 사용자 A/B 격리·타인 404·다음 저장 거래일 시가 테스트 통과 |
| 본인 계좌·최근 원장 읽기 전용 | 충족 | owner 범위 조회와 격리 테스트 통과 |
| CSRF·GET 읽기 전용·외부 수집 미호출 | 충족 | 신규 회귀 테스트 17개 통과 |
| 전체 검사와 반응형 확인 기록 | **미충족** | 전체 테스트 1개 실패, 수동 화면 확인 기록 없음 |
| 인수인계와 논리적 구현 커밋 | **미충족** | 인수인계 파일과 구현 커밋 모두 없음 |

## 발견 사항

### P1 — 전체 Django 테스트가 통과하지 않는다

- 위치: `backend/trading/tests.py:785`, `backend/templates/trading/setup.html:21`
- 재현: Docker에서 `python manage.py test trading` 실행 시 101개 중 1개가 실패한다.
- 원인: 데이터 준비 화면의 3단계를 의도적으로 `대시보드 확인`에서 `가상 매수·체결`로 바꿨지만, 기존 회귀 테스트는 옛 문구를 계속 기대한다.
- 영향: 기능 자체보다 테스트 갱신 누락이지만, 작업 명세의 “전체 Django 테스트 통과” 완료 기준을 위반한다.
- 최소 수정: 기존 테스트가 새 3단계 문구와 `/trade`, `/orders` 연결을 검증하도록 갱신한 뒤 전체 101개 이상을 다시 실행한다.

### P1 — 필수 인수인계와 구현 커밋이 없다

- 위치: 누락된 `docs/handoffs/T-011-claude-handoff.md`, 현재 작업 트리
- 증거: `git status`에 구현 파일 11개가 수정·미추적 상태이고, 현재 HEAD `e34fc45`에는 기획 문서만 있다.
- 영향: 변경 파일 전체 목록, 완료 기준별 구현 위치, 자동·수동 검증 결과, 제한 사항을 재현할 수 없고 안전하게 push·PR·병합할 단위도 없다.
- 최소 수정: 위 P1과 아래 P2를 반영하고 명세 91~102행의 필수 내용을 인수인계에 기록한 뒤 논리적 구현 커밋을 만든다. push·병합은 하지 않는다.

### P2 — 주소창의 임의 주문 ID가 성공 안내로 표시된다

- 위치: `backend/trading/views.py:458-459`, `backend/templates/trading/orders.html:11-15`
- 재현 예: 로그인 사용자가 `/orders?created=999999` 또는 타인의 주문 ID를 직접 열면, 해당 주문이 자신의 목록에 없어도 “주문을 만들었습니다”라는 성공 안내가 표시된다. `executed`도 같다.
- 영향: 데이터 유출이나 실제 상태 변경은 없지만, 실행되지 않은 가상 주문을 성공했다고 잘못 안내해 학습 장부의 신뢰성을 떨어뜨린다.
- 최소 수정: query parameter가 정수이며 현재 사용자의 조회된 주문 ID에 포함될 때만 안내를 표시한다. `created`·`executed` 각각의 임의 값과 타인 주문 ID 회귀 테스트를 추가한다.

## 병합 판단

**수정 후 재검증 필요.** P0는 없고 핵심 사용자 격리·가상 체결 테스트는 통과했지만, P1 두 건 때문에 현재 상태를 완료 또는 병합 가능으로 승인하지 않는다. Claude가 테스트 회귀, 성공 안내 검증, 인수인계와 구현 커밋을 마치면 Codex가 전체 Docker 테스트와 문서·diff를 다시 대조한다.

---

## 수정본 재검토 — 2026-11-18

### Git·인수인계 대조

- 구현 `112f2e4`, 테스트·회귀 수정 `539e9a5`, 인수인계 `25092b9`의 세 논리적 커밋을 확인했다.
- 이전에 없던 `docs/handoffs/T-011-claude-handoff.md`가 생성됐고, 변경 파일·완료 기준·자동 테스트·반응형 화면 확인·제외 범위를 구분해 기록했다.
- 이전 P1인 setup 회귀 테스트는 새 문구와 `/trade`·`/orders` 링크를 검증하도록 갱신됐다.
- 이전 P2인 임의·잘못된 형식·타인 주문 ID 성공 안내는 `_own_order_id`로 차단됐고 두 회귀 테스트가 추가됐다.
- 작업 트리의 유일한 미추적 파일은 Codex가 작성 중인 이 검토 문서다. Claude 구현 파일은 모두 커밋됐다.

### Codex 독립 실행 결과

| 검사 | 결과 |
|---|---|
| `docker compose up -d --build web` | 성공, PostgreSQL `db` healthy, `web` 기동 |
| `python manage.py test trading` | **103개 실행, 모두 통과** |
| `python manage.py check` | 문제 없음 |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `git diff --check origin/dev...HEAD` | 오류 없음 |
| `GET /health` | HTTP 200, database connected |
| 데모 사용자 정리 확인 | `demo@example.com` 사용자 0명 |
| OAuth 설정 존재 여부 | 값은 출력하지 않고 확인한 결과 `True` |

테스트 출력의 `pykrx 조회 실패` 한 줄은 기존 외부 실패 경로 테스트에서 발생했으며 103개 전체 결과는 `OK`였다. 실제 pykrx 네트워크 수집은 실행하지 않았다.

### 완료 기준 재판정

| 완료 기준 | 판정 | Codex 근거 |
|---|---|---|
| 다섯 화면·공통 navigation·비로그인 차단 | 충족 | diff와 navigation 테스트 통과 |
| 사용자별 pending 가상 매수와 303 PRG | 충족 | 서비스 호출·소유권 범위·회귀 테스트 통과 |
| 본인 주문만 조회·다음 저장 거래일 시가 수동 체결 | 충족 | A/B 격리, 타인 404, no-fetch, pending 유지 테스트 통과 |
| 본인 계좌·최근 원장 읽기 전용 | 충족 | 사용자별 계좌·원장 조회와 GET 무쓰기 테스트 통과 |
| CSRF·실제 거래 금지·범위 유지 | 충족 | CSRF 강제 테스트와 diff 확인. 실제 계좌·실주문·자동매매 경로 없음 |
| 전체 자동 검증 | 충족 | 103개 테스트·check·migration dry-run·diff check 통과 |
| 반응형 수동 확인 기록 | 기록 충족 | 인수인계에 1440·1024·768·375px 결과가 자동 테스트와 구분돼 있음. Codex가 화면을 별도로 재현한 결과는 아님 |

### P2 — OAuth 제한 사항 설명이 현재 로컬 상태와 다르다

- 위치: `docs/handoffs/T-011-claude-handoff.md:86-88`
- 인수인계는 `실제 Google OAuth는 로컬에 미설정`이라고 기록했지만, Codex가 비밀값을 출력하지 않고 Django 설정의 존재 여부만 확인한 결과 현재 컨테이너는 Google OAuth 설정이 활성화돼 있다. 사용자는 T-010-P1에서 실제 Google 로그인 성공도 이미 확인했다.
- T-011에서 실제 OAuth 흐름을 다시 실행하지 않은 사실은 맞지만, `미설정`과 `이번 작업에서 재검증하지 않음`은 다른 상태다.
- 최소 수정: `현재 로컬에는 OAuth 설정이 있으나 T-011에서는 실제 Google 로그인 흐름을 다시 실행하지 않았고, 화면 검증은 데모 세션으로 수행했다`고 고친다. 비밀값·길이·마스킹값은 기록하지 않는다.

## 수정본 병합 판단

**서비스 구현과 자동 검증은 승인 가능하다.** 이전 P1 두 건과 기능 P2는 해결됐고 새 P0·P1은 없다. 다만 인수인계의 OAuth 상태 설명 한 줄은 실제 상태와 다르므로, push·PR 전에 위 P2 문서만 바로잡고 커밋하는 것을 권장한다. 이 수정은 서비스 코드를 건드리지 않으므로 Codex는 문서 diff만 확인하면 최종 승인할 수 있다.

---

## 최종 확인 — 2026-11-30

- 현재 브랜치 `codex/ui-flow`, HEAD `16e0c5f`, 작업 트리 깨끗함. `origin/dev` 대비 T-011 범위의 화면·view·form·테스트·명세·인수인계·검토 문서만 변경됐다.
- `16e0c5f`는 인수인계의 OAuth 상태 설명만 수정했다. 이전 독립 검증 시점인 `25092b9` 이후 서비스 코드와 테스트 코드는 변경되지 않았다(`git diff --name-status 25092b9..HEAD`).
- 인수인계는 로컬 OAuth 설정이 존재하지만 T-011에서 실제 Google 로그인은 다시 실행하지 않았고 화면 검증에는 데모 세션을 사용했다고 명확히 기록한다. Client ID·Secret·값의 길이·마스킹값은 기록하지 않았다. 앞서 남은 P2는 해결됐다.
- `git diff --check origin/dev...HEAD` 통과. 로컬 `backend/.venv`에서 `python manage.py check`는 `System check identified no issues (0 silenced).`로 통과했다.
- 오늘 Docker 엔진에 연결할 수 없어 PostgreSQL 기반 `manage.py test trading` 103개와 migration dry-run을 다시 실행하지 못했다. 로컬 migration dry-run 시도는 DB 설정 미주입으로 `settings.DATABASES is improperly configured`가 발생했다. 이는 코드 실패 판정이 아니라 **오늘 재검증 불가**로 기록한다. 2026-11-18의 Docker 독립 검증에서는 같은 서비스·테스트 코드로 103개 테스트, `check`, migration dry-run이 통과했다.
- 1440·1024·768·375px 화면 결과는 Claude 인수인계의 수동 확인 기록이다. Codex가 이번 확인에서 브라우저로 재현한 결과는 아니다. 실제 Google OAuth 재로그인 및 KRX/pykrx 네트워크 수집 성공도 T-011에서 재검증하지 않았다.

### 최종 판정

**T-011 완료·병합 가능.** 기존 P1 두 건과 P2 두 건이 해결됐고 새 P0·P1·P2는 확인되지 않았다. 오늘 DB 테스트를 재실행하지 못한 제한을 위에 명시하며, 서비스 코드가 이전 독립 통과 시점과 동일하다는 Git 증거를 근거로 승인한다. push·PR·병합은 이번 검증에서 수행하지 않았다.

---

## Docker 재검증 — 2026-12-03

- Docker 엔진에는 연결됐지만 확인 당시 이 프로젝트의 `db`·`web` 컨테이너가 중지돼 있었다. 기존 DB 볼륨을 삭제하거나 초기화하지 않고 `docker compose up -d --build web`로 다시 기동했다.
- `docker compose ps`: `db`는 `healthy`, `web`은 `Up`이며 호스트 포트 3000에 연결됐다.
- `docker compose exec -T web python manage.py test trading`: **103개 실행, 모두 통과**. 출력의 `pykrx 조회 실패`는 기존 실패 경로 테스트에서 나왔고 전체 결과는 `OK`였다.
- `docker compose exec -T web python manage.py check`: `System check identified no issues (0 silenced).`
- `docker compose exec -T web python manage.py makemigrations --check --dry-run`: `No changes detected`.
- 호스트의 `GET http://localhost:3000/health`: HTTP 200, `status: ok`, `database: connected`.
- `git diff --check origin/dev...HEAD`: 오류 없음. 재검증 전 서비스·테스트 코드 변경은 없었고 작업 트리는 깨끗했다.
- 반응형 화면, 실제 Google 재로그인, KRX/pykrx 실네트워크 수집은 이번 재검증에서 실행하지 않았다. 자동 테스트와 실 DB 연결 확인을 이들 수동·외부 검증으로 확대 해석하지 않는다.

**판정 유지: T-011 완료·병합 가능.** 앞서 재실행하지 못했던 DB 기반 자동 검사를 이번에 독립 실행했다. 새 P0~P2 발견 사항은 없다. PR #13은 아직 병합하지 않았다.
