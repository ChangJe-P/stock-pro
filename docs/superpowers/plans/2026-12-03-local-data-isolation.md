# 로컬 검증·학습 데이터 분리 구현 계획

> **구현 담당:** Claude Code. `AGENTS.md`의 역할·브랜치·인수인계 규칙을 따르고, 이 계획은 `docs/tasks/T-012-local-data-isolation.md`를 실행 가능한 단위로 풀어 쓴다.

**목표:** 기존 가상계좌 데이터를 건드리지 않고 별도 PostgreSQL 볼륨의 깨끗한 학습 환경으로 안전하게 전환할 수 있게 한다.

**구조:** 하나의 `docker-compose.yml`을 서로 다른 Compose 프로젝트 이름으로 실행한다. 기존 `stock-pro`는 검증 기록으로 유지하고 새 `stock-pro-study`가 별도 named volume을 사용한다. 같은 호스트 포트·Google OAuth callback을 쓰므로 PowerShell 도구가 한쪽을 멈춘 뒤 다른 쪽을 시작한다.

**기술:** Windows PowerShell, Docker Compose, Django/PostgreSQL 기존 구성. 새 Python/JavaScript 패키지나 Django migration은 없다.

**명세:** `docs/tasks/T-012-local-data-isolation.md`

## 공통 제약과 리뷰 초점

- 실제 돈·증권계좌·실주문·자동매매를 추가하지 않는다. 기존 계좌·원장·주문·볼륨을 삭제·초기화·재계산하지 않는다.
- `.env`의 실제 값·길이·마스킹 값 및 전체 연결 문자열을 읽어 출력하지 않는다. `.env`는 로컬에만 두고 커밋하지 않는다.
- Windows PowerShell 5.1에서 동작하고, 주석·사용자 안내는 한국어로 쓴다.
- `-WhatIf`는 Docker 엔진이 꺼져 있어도 사전 검사·Docker 호출·상태 변경 없이 예정된 두 프로젝트와 작업만 보여야 한다.
- 기존 프로젝트의 DB 볼륨이 없으면 `legacy` 대상으로 빈 볼륨을 자동 생성하지 않아야 한다.
- 대상 기동이 실패해도 원본 볼륨을 건드리지 않고, 어느 프로젝트가 실행 중인지와 비파괴 복구 명령을 출력해야 한다.

## 변경 파일 지도

| 파일 | 책임 |
|---|---|
| `scripts/Use-JumongData.ps1` | 프로젝트 선택, 사전 검사, 비파괴 중지·기동, 미리보기와 실패 안내 |
| `scripts/tests/Test-Use-JumongData.ps1` | 실제 Docker 호출 없는 파서·미리보기·안전 경로 검사 |
| `docs/LOCAL_DATA_ISOLATION.md` | 환경의 의미, 전환·복귀·검증·문제 해결 순서 |
| `README.md`, `docs/ENVIRONMENT.md` | 새 운영 안내로 연결하고 위험한 볼륨 삭제 명령의 의미를 명확히 설명 |
| `docs/handoffs/T-012-claude-handoff.md` | 변경·실행·미실행·제한을 Codex에 넘김 |

## 작업 1 — 전환 도구와 비파괴 검사

**입력:** `docs/tasks/T-012-local-data-isolation.md`, 루트 `docker-compose.yml`, 기존 `.env`의 **존재 여부**.

**출력 인터페이스:** `powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy|study [-WhatIf]`. 대상 인자는 필수이며 다른 값은 거부한다. `-WhatIf`는 표준 PowerShell `SupportsShouldProcess`를 사용하거나 동일한 무변경 동작을 보장한다.

- [ ] `scripts/tests/Test-Use-JumongData.ps1`에서 PowerShell 파싱 오류 없음, 필수 인자/잘못된 대상 거부, 양방향 `-WhatIf`의 대상 프로젝트와 `stop → up` 순서, 금지된 삭제 명령 부재를 검사한다. 테스트는 Docker와 `.env`가 없어도 실행된다.
- [ ] 테스트를 실행해 아직 스크립트가 없어서 실패하는 것을 확인한다.
- [ ] `scripts/Use-JumongData.ps1`을 작성한다. `$PSScriptRoot`에서 저장소 루트를 찾고, 고정된 두 프로젝트 이름은 `stock-pro`와 `stock-pro-study`로 제한한다. 배열 인자로 `docker compose -p <project> ...`를 호출하며 문자열 명령 조립·`Invoke-Expression`을 사용하지 않는다.
- [ ] `-WhatIf`에서는 Docker 호출 없이 예정된 `source stop`, `target up -d --build`를 출력한다. 실제 실행에서는 `.env`·Docker/Compose를 사전 검사하고, `legacy` 대상일 때 Docker 볼륨 레이블 `com.docker.compose.project=stock-pro` 및 `com.docker.compose.volume=postgres-data`를 확인한다. 누락 시 `up`을 호출하지 않는다.
- [ ] 실제 전환은 **다른 프로젝트 `stop` 후 대상 프로젝트 `up -d --build`만** 호출한다. `down`, `-v`, `volume rm`, `prune`, DB SQL 변경을 호출하지 않는다. 실패 시 비밀값 없이 현재 상태와 대상/원본에 대한 안전한 `stop`/`up` 복구 명령만 안내한다.
- [ ] 테스트를 다시 실행해 통과를 확인한다. 이어 `-Target study -WhatIf`, `-Target legacy -WhatIf`의 표시 결과를 인수인계에 기록한다. 실제 프로젝트 전환은 하지 않는다.

## 작업 2 — 로컬 사용 설명과 위험 경계

- [ ] `docs/LOCAL_DATA_ISOLATION.md`에 왜 과거 주문이 현실적인 수익률을 만들지 못하는지, 기존 환경과 새 환경의 분리 단위(프로젝트·DB 볼륨·로그인 데이터), 같은 포트 때문에 동시 실행하지 않는 이유를 쓴다.
- [ ] 미리보기와 실제 전환 명령, `/health` 확인, 새 환경 Google 로그인 및 명시적 계좌 시작, 학습용 실제 일봉 수집, 기존 환경 복귀 순서를 쓴다. 실제 환경 전환과 데이터 수집은 이 문서 작성 중 실행하지 않는다.
- [ ] 기존 환경의 볼륨 존재와 두 환경의 볼륨 레이블을 **값이 아닌 이름·프로젝트만** 확인하는 명령을 적는다. `--env-file`만 바꿔서는 `web.env_file: .env`의 비밀값 공급이 바뀌지 않는다는 점을 설명한다.
- [ ] `README.md`와 `docs/ENVIRONMENT.md`에서 위 문서로 연결하고, 현재의 `docker compose down -v`가 named volume을 삭제하므로 이 프로젝트 데이터 보존 절차에 쓰지 말라고 명확히 경고한다. README의 예시 명령은 삭제하거나 안전한 설명으로 교체한다.

## 작업 3 — 최종 검증과 인수인계

- [ ] PowerShell 파서 검사와 `scripts/tests/Test-Use-JumongData.ps1`를 실행한다. 명령·결과·미실행을 구분해 기록한다.
- [ ] `git diff --check origin/dev...HEAD`, `git status`, 변경 파일 목록을 확인한다. 서비스 코드, migration, Compose, `.env`, 비밀값이 변경되지 않았는지 확인한다.
- [ ] `docs/handoffs/T-012-claude-handoff.md`에 변경 파일 전체 목록, 완료 기준별 위치, 실제 실행한 명령·결과, 기존 DB/볼륨 불변과 **실환경 전환·OAuth·pykrx 실데이터는 미검증**이라는 제한, 복구 방법을 적는다.
- [ ] 문서·도구·검사 파일을 논리적으로 커밋한다. push·PR·병합은 하지 않는다.

## Codex 인수 후 실환경 검증

`docs/tasks/T-012-local-data-isolation.md`의 마지막 절을 따른다. 기존 환경의 계좌·주문·원장 기준값을 기록한 다음 새 프로젝트에 빈 DB가 생겼는지, 동일 Google 사용자가 새 가상계좌를 시작하는지, 복귀 시 기존 값이 보존되는지 확인한다. 이 검증 전에는 도구의 `-WhatIf` 통과를 실제 데이터 격리 성공으로 표현하지 않는다.
