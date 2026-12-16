---
task_id: T-012
status: planned
branch: codex/isolation
base: origin/dev (7875b85)
---

# T-012 로컬 검증 데이터와 학습 데이터 분리

## 목적과 확인된 문제

현재 로컬 PostgreSQL에는 T-004 통합 검증 때 **직접 입력한** `005930` 다음 거래일 시가 1,001원으로 체결한 가상 주문·현금 원장이 남아 있다. `docs/handoffs/T-004-claude-handoff.md`는 이 가격을 직접 시드했고 당시 pykrx를 호출하지 않았다고 기록한다. 2026-12-03 실제 pykrx 수집으로 같은 날의 `005930` 시가 78,500원·종가 77,000원을 저장한 뒤, 이 과거 주문과 실제 종가가 대시보드에서 합쳐져 `005930` 수익률 +7,589.75%, 계좌 수익률 +2.25%가 표시됐다. 산술은 맞지만 현실적인 학습 성과가 아니다.

**목표:** 기존 로컬 DB·사용자·가상계좌·주문·원장을 그대로 보존하고, 앞으로의 실제 일봉 학습을 시작할 빈 DB를 별도 로컬 환경에 마련한다. 두 환경의 DB 볼륨을 혼동하지 않고 전환·검증하는 절차를 제공한다.

## 대안 비교

| 방법 | 기존 기록 보존 | 같은 Google 계정의 깨끗한 학습 시작 | 비용·위험 | 판단 |
|---|---|---|---|---|
| **A. Compose 프로젝트와 PostgreSQL 볼륨 분리** | 기존 프로젝트·볼륨을 그대로 둔다 | 새 프로젝트의 빈 DB에서 로그인 후 새 가상계좌를 명시적으로 시작한다 | 같은 호스트 포트를 쓰므로 한 번에 한 환경만 실행한다. 전환 절차가 필요하다 | **이번 작업의 권장안**. 기존 Django 모델·migration·주문 계산을 바꾸지 않는다 |
| B. 같은 DB에서 과거 계좌를 보관하고 새 계좌를 활성화 | 보관할 수 있다 | 가능 | 현재 `VirtualAccount.owner`가 사용자와 1:1이므로 계좌 모델·소유권·화면·원장 조회·migration을 함께 바꿔야 한다. 여러 계좌 제품 정책도 새로 결정해야 한다 | 다계좌 기능이 실제로 필요해질 때 별도 기획 |
| C. 과거 테스트 주문을 평가에서만 제외 | 주문 행은 남는다 | 겉보기만 가능 | 현금 원장에는 -3,004원이 남아 보유·현금·총손익이 서로 맞지 않는다. 기존 주문의 출처 칼럼도 `pykrx`이지만 연결 실행은 존재하지 않아 출처 필터만으로 안전하게 판별할 수 없다 | 채택하지 않음 |

행 삭제·원장 수정·계좌 초기화·`docker compose down -v`는 사용자가 금지했다. A는 이 작업 없이 분리된다. Docker Compose는 프로젝트 이름으로 리소스를 구분하며, 프로젝트별 이름이 붙은 볼륨은 일반 `stop`/`up`으로 유지된다. 근거: [Compose 프로젝트 이름](https://docs.docker.com/compose/how-tos/project-name/), [Compose 볼륨](https://docs.docker.com/reference/compose-file/volumes/), [Compose down의 볼륨 옵션](https://docs.docker.com/reference/cli/docker/compose/down/).

## 선택한 설계

1. **기존 검증 환경:** 현재 Compose 프로젝트 `stock-pro`와 그 PostgreSQL named volume을 그대로 보존한다. 기존 Google 사용자·계좌·주문·원장을 이동하거나 재계산하지 않는다. 실제 볼륨 식별은 Docker의 `com.docker.compose.project`·`com.docker.compose.volume` 레이블로 확인하며 이름을 추측하지 않는다.
2. **새 학습 환경:** 같은 `docker-compose.yml`을 `-p stock-pro-study`로 실행한다. Compose 프로젝트가 달라 PostgreSQL named volume·컨테이너·네트워크가 분리된다. 새 프로젝트의 빈 DB에 Django migration을 적용하고, 동일 Google 로그인 사용자가 `/setup`에서 **직접** 10,000,000원 가상계좌를 시작한다. 기존 계좌·주문·원장·일봉을 복사하거나 자동으로 시드하지 않는다.
3. **포트·OAuth:** 두 환경은 현재 `.env`의 호스트 포트와 Google OAuth callback을 공유한다. 포트 충돌을 막기 위해 한 번에 한 환경만 실행한다. 기존 환경을 `stop`한 다음 새 환경을 `up`하고, 반대로 돌아갈 때도 새 환경을 `stop`한 뒤 기존 환경을 `up`한다. 두 프로젝트에 별도 OAuth 비밀값을 복제하지 않는다.
4. **설정:** `docker-compose.yml`의 `web.env_file: .env`가 실제 컨테이너 설정을 읽는다. `--env-file`만 다른 파일로 지정해서 컨테이너 비밀값까지 바뀐다고 가정하지 않는다. 이번 범위는 기존 로컬 `.env` 하나를 재사용하며 실제 값·길이·마스킹 값은 출력하지 않는다. Google 로그인은 기존 `openid`·`email`·`profile`만 사용한다.
5. **학습 데이터 규칙:** 새 환경에서는 pykrx 일봉을 현재 운영자만 명시적으로 수동 수집한다. 계좌·주문은 사용자 소유 범위를 유지하고 가상 현금만 사용한다. 통합 테스트용 가격 직접 시드·수동 SQL·과거 계좌 import는 새 학습 환경에서 하지 않는다. Django 자동 테스트는 별도의 테스트 DB에서 실행한다.
6. **도구:** Windows PowerShell 전환 스크립트 `scripts/Use-JumongData.ps1 -Target legacy|study`를 제공한다. `-WhatIf`는 어떤 프로젝트를 중지·시작할지만 보여 주고 Docker·DB를 변경하지 않는다. 스크립트는 실행 전 Docker/Compose와 루트 `.env` 존재를 확인하고, `legacy` 전환 전에는 기존 레이블의 DB 볼륨이 실제 존재하는지 확인한다. 기존 볼륨이 없으면 빈 DB를 만들지 않고 실패한다. `stop`과 `up -d --build`만 사용하며 삭제·초기화 명령은 포함하지 않는다. 대상 기동 실패 시 비밀값 없이 상태와 수동 복구 명령을 안내한다.

## 구현 범위

- 생성: `scripts/Use-JumongData.ps1` — 로컬 환경 전환, `-WhatIf`, 사전 검사, 실패 안내.
- 생성: `scripts/tests/Test-Use-JumongData.ps1` — Docker·DB를 건드리지 않는 미리보기/인자/금지 명령 회귀 검사(외부 테스트 의존성 없음).
- 생성: `docs/LOCAL_DATA_ISOLATION.md` — 두 프로젝트와 볼륨 확인, 전환·복귀, 초기 학습, 비밀값·문제 해결 절차.
- 수정: `README.md`, `docs/ENVIRONMENT.md` — 안전한 로컬 데이터 환경 사용법과 기존 `down -v` 명령의 데이터 삭제 위험 안내.
- 생성: `docs/handoffs/T-012-claude-handoff.md` — 변경 파일·명령·결과·미실행 항목·제한.

**변경하지 않음:** Django 모델·view·template·주문/포트폴리오 계산·migration·JSON API·`docker-compose.yml`·`.env`·OAuth/KRX 설정·의존성. 실제 계좌·실주문·자동매매 경로를 추가하지 않는다.

## 검증 절차와 완료 기준

### Claude가 구현 중 수행할 안전한 검사

1. `git diff --check origin/dev...HEAD`와 변경 파일 목록으로 위 문서·스크립트만 있는지 확인한다.
2. PowerShell 파서 검사와 `scripts/tests/Test-Use-JumongData.ps1`를 실행한다. `-WhatIf`가 양방향 `stop → up`의 정확한 프로젝트를 출력하고 Docker 프로세스·DB·볼륨에 접근하지 않는지 확인한다.
3. 스크립트·문서에서 `down -v`, `volume rm`, `system prune`, `DROP`, `TRUNCATE`, 계좌·주문·원장 변경, 비밀값 출력 경로가 없는지 확인한다. README의 기존 위험한 예시는 경고 또는 제거 대상으로 검토한다.
4. 실제 로컬 환경 전환·새 DB 생성·Google 로그인·pykrx 수집은 **Claude 구현 중에는 수행하지 않는다.** 기존 사용자의 실행 중인 웹과 DB를 건드리지 않는다. 미실행을 통과로 기록하지 않는다.

### 구현 인수인계 후 Codex가 별도로 수행할 실환경 확인

1. 현재 `stock-pro`의 DB 볼륨 레이블, 사용자/계좌/주문/원장 건수와 합계를 비밀값 없이 기록한다.
2. 명시적 `study` 전환 후 두 프로젝트의 DB 볼륨 이름·레이블이 다른지 확인한다. `/health`와 Google 로그인 후 `/setup`의 빈 계좌/주문 상태를 확인한다. 새 계좌 생성은 사용자 명시적 동작으로만 한다.
3. 새 학습 환경에서 한 종목·짧은 기간의 pykrx 실제 일봉을 수동 수집하고, 가상 매수·다음 거래일 시가 수동 체결·대시보드 수익률을 확인한다. 검증용 시드 가격을 넣지 않는다.
4. `legacy`로 복귀해 기존 사용자·계좌·주문·원장 건수와 합계가 1번과 동일한지 확인한다. `study` 볼륨도 유지되는지 확인한다.
5. 어느 단계든 실패하면 그 원인과 미검증 범위를 기록한다. 데이터 삭제·재초기화로 우회하지 않는다.

**이번 작업의 완료 기준:** 비파괴 전환 도구와 문서가 준비되고 안전한 미리보기 검사가 통과한다. 실제 두 환경의 데이터 격리 성공은 뒤따르는 Codex 실환경 검증 결과로만 확정한다.
