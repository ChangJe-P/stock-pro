---
task_id: T-012
branch: codex/isolation
base: origin/dev (7875b85)
reviewed_head: 5f76704
status: changes_requested
reviewed_at: 2026-12-03
---

# T-012 Codex 검토

## 범위와 근거

- `docs/handoffs/T-012-claude-handoff.md`, `docs/tasks/T-012-local-data-isolation.md`, 구현 계획, `AGENTS.md`, 사용자별 가상계좌 Skill, `origin/dev...HEAD` diff를 대조했다.
- 계획 커밋 `2409db2` 이후 구현·가이드·인수인계 커밋은 `11625fd`, `c90e089`, `5f76704`다. 변경은 PowerShell 도구·검사와 문서 6개 파일뿐이다. Django 서비스 코드·migration·Compose·`.env` 변경은 없다. 작업 트리는 깨끗하다.
- 기존 가상계좌·주문·원장 및 볼륨을 삭제·초기화하지 않았다. 실제 데이터 환경 전환은 이 검토에서도 실행하지 않았다.

## 독립 실행 결과

| 검사 | 결과 |
|---|---|
| `git diff --check origin/dev...HEAD` | 통과, 공백 오류 없음 |
| `powershell -NoProfile -File scripts/tests/Test-Use-JumongData.ps1` | **모든 검사 통과, exit 0**. 초기 샌드박스 실행은 PowerShell 실행 정책 레지스트리 접근 제한으로 스크립트 시작 전 실패했고, 같은 명령을 권한 있는 환경에서 재실행해 통과했다. 코드 테스트 실패로 간주하지 않는다 |
| `...Use-JumongData.ps1 -Target study -WhatIf` | exit 0; `stock-pro stop → stock-pro-study up -d --build` 출력 |
| `...Use-JumongData.ps1 -Target legacy -WhatIf` | exit 0; `stock-pro-study stop → stock-pro up -d --build` 출력 |
| `docker volume ls`의 Compose 레이블 필터 | 기존 `stock-pro_postgres-data` 볼륨 확인. `stock-pro-study` 레이블 볼륨은 아직 없음 |
| `docker compose ps` | 기존 `db` healthy, `web` Up. 학습용 프로젝트는 컨테이너 없음 |
| 실제 `-Target study`·`legacy`, 새 DB·로그인·pykrx | **미실행·미검증**. 미리보기 성공을 실제 분리 성공으로 확대하지 않는다 |

## 완료 기준 대조

| 기준 | 판정 | 근거 |
|---|---|---|
| 별도 Compose 프로젝트·볼륨 방식, 기존 DB 보존 | 설계 충족·실환경 미확인 | 코드가 `stop`·`up`만 호출하고 실제 기존 볼륨 레이블 필터는 현재 볼륨과 일치. 전환은 실행하지 않음 |
| 필수 Target·양방향 무변경 미리보기 | 충족 | 독립 PowerShell 검사와 두 직접 실행 통과 |
| 기존 볼륨 누락 시 빈 legacy DB 방지 | **미충족** | 스크립트 자체는 중단하지만 오류 안내와 가이드가 곧바로 빈 DB를 생성할 수 있는 명령을 제시함(P1) |
| 비밀값·실제 거래 경계, 범위 제한 | 충족 | `.env` 내용·실제 자격증명·계좌 정보·실주문 경로를 추가하지 않음. 변경 파일 목록 확인 |
| 사용 가이드·인수인계 | 부분 충족 | 절차와 미실행 구분은 명확하지만 누락 볼륨 복구 안내를 수정해야 함 |

## 발견 사항

### P1 — 기존 볼륨이 없을 때 빈 legacy DB 생성 명령을 안내한다

- 위치: `scripts/Use-JumongData.ps1:101`, `docs/LOCAL_DATA_ISOLATION.md:101-102`; 실패 복구 일반 안내도 스크립트 `:126`과 가이드 `:103-109`에서 기존 환경 `up`을 조건 없이 제시한다.
- 스크립트의 누락 볼륨 사전 검사는 `legacy` 전환을 중단한다. 그러나 예외 메시지와 가이드는 `docker compose -p stock-pro up -d --build`를 실행하라고 한다. 이 명령은 기존 볼륨이 없으면 새 빈 `postgres-data`를 만들 수 있어, 사용자가 원래 기록이 복구됐다고 오해하거나 새 계좌를 시작할 위험이 있다.
- 사용자 요구는 기존 DB·주문·원장 보존이며, 작업 명세도 `legacy`의 빈 DB 자동 생성을 금지한다. **볼륨 누락 시 생성 명령을 제시하지 말고** 기존 볼륨·백업·프로젝트 레이블을 확인하도록 안내해야 한다. 복구용 `legacy up`도 기존 볼륨이 확인된 경우에만 제시하고, 확인할 수 없으면 중단 상태를 유지해야 한다.
- 자동 검사는 실행 경로·문구의 이 모순을 잡지 못했다. 볼륨이 없는 경우 안내에 새 DB 생성 명령이 없다는 회귀 검사를 추가한다. 실제 볼륨 삭제로 테스트하지 않는다.

### P2 — 복구 명령이 스크립트의 실행 위치 독립성을 유지하지 않는다

- 위치: `scripts/Use-JumongData.ps1:125-126`, `docs/LOCAL_DATA_ISOLATION.md:103-109`.
- 실제 전환은 `$PSScriptRoot`에서 찾은 절대 Compose 파일을 `-f`로 전달하므로 다른 작업 디렉터리에서 실행할 수 있다. 하지만 실패 시 출력하는 복구 명령은 `-f`가 없어 현재 디렉터리의 다른 Compose 파일을 쓰거나 실행에 실패할 수 있다.
- 출력 명령에 이 저장소의 Compose 파일을 명시하거나, 먼저 저장소 루트로 이동하라고 안내한다. 다른 프로젝트를 건드리지 않도록 복구 조건도 P1의 볼륨 확인과 함께 표시한다.

### P2 — 성공 문구가 웹 상태 확인보다 앞서고 호스트를 고정한다

- 위치: `scripts/Use-JumongData.ps1:120`.
- `up -d --build`의 종료 코드 0 직후 `전환 완료: 현재 활성 프로젝트`를 출력하지만 Django의 `/health`나 `web` 상태는 확인하지 않는다. 컨테이너가 직후 중지돼도 완료로 읽힐 수 있다. 같은 문자열에 `localhost`를 직접 적어 호스트를 코드에 하드코딩하지 말라는 `AGENTS.md` 규칙과도 맞지 않는다.
- `Compose 기동 명령 완료, 상태 확인 필요`처럼 실제 확인 범위로 문구를 제한하고, 접속 주소는 환경 설정 문서를 보도록 안내한다. 또는 비밀값 없는 상태 확인을 거쳐 완료를 표시한다. 이번 범위에서 실제 전환은 여전히 별도 Codex 검증으로 남긴다.

## 병합 판단과 다음 확인

**수정 후 재검증 필요.** 비파괴 미리보기와 변경 범위는 양호하지만, P1의 복구 안내는 이 작업의 핵심 데이터 보존 목적과 충돌한다. Codex는 서비스 구현을 수정하지 않았으며 이 리뷰 문서만 남겼다. Claude가 P1과 두 P2의 문구·검사를 수정한 뒤, Codex가 인수인계·diff·PowerShell 안전 검사를 다시 확인한다. 실제 두 DB 분리와 Google 로그인·일봉 수집은 별도 실환경 검증 전까지 미확인이다. push·PR·병합은 하지 않는다.
