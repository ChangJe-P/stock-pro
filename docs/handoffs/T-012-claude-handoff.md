---
task_id: T-012
title: 로컬 검증·학습 데이터 분리
branch: codex/isolation
base: dev
owner: Claude Code
reviewer: Codex
---

# T-012 인수인계

기존 로컬 DB·사용자·가상계좌·주문·현금 원장을 **삭제·수정·복사하지 않고**, 깨끗한 학습용
PostgreSQL 볼륨으로 안전하게 전환하는 **로컬 도구·문서**만 추가했다. Django 서비스 코드·모델·
migration·view·template·JSON API·`docker-compose.yml`·`.env`·OAuth/KRX 설정·의존성은 바꾸지 않았다.
이번 단계에서 실제 환경 전환·새 DB 생성·Google 로그인·pykrx 수집은 하지 않았다(미리보기만 실행).

## 변경·생성 파일과 요구사항별 위치

| 파일 | 상태 | 요구사항 / 역할 |
|---|---|---|
| `scripts/Use-JumongData.ps1` | 신규 | 범위 1·2: `-Target legacy|study`(필수, ValidateSet), `-WhatIf` 무변경 미리보기. 실제 전환은 "대상 외 프로젝트 `stop` → 대상 `up -d --build`"만, 배열 인자(`& docker @args`)로 호출. 사전 검사(docker CLI·compose 파일·`.env` 존재·Compose v2). `legacy`는 레이블 `com.docker.compose.project=stock-pro`·`com.docker.compose.volume=postgres-data`로 기존 볼륨 확인 후 없으면 중단(빈 DB 미생성). 실패 시 비밀값 없이 상태·`stop`/`up` 복구 안내 |
| `scripts/tests/Test-Use-JumongData.ps1` | 신규 | 범위 3: 파싱 오류·필수 인자·잘못된 대상·양방향 `-WhatIf`(대상 프로젝트·`stop → up` 순서)·금지 삭제 명령 부재를 Docker/DB/비밀값 없이 검사. 외부 테스트 패키지 미사용 |
| `docs/LOCAL_DATA_ISOLATION.md` | 신규 | 범위 4: 오염 원인, 두 환경(프로젝트·DB 볼륨·로그인 데이터) 경계, 미리보기·전환·복귀, 새 계좌 시작, 볼륨 확인(이름·프로젝트만), 실패 복구, `--env-file`만으로는 `web.env_file: .env` 비밀값 공급이 안 바뀜을 설명 |
| `README.md` | 수정 | 범위 4: `docker compose down -v` 위험 경고로 교체(`stop` 안내 + 가이드 링크) |
| `docs/ENVIRONMENT.md` | 수정 | 범위 4: 데이터 보존·분리 가이드 링크, `down -v` 경고 |
| `docs/handoffs/T-012-claude-handoff.md` | 신규 | 이 문서 |

**고정 설계값**: Compose 프로젝트는 `stock-pro`(legacy)·`stock-pro-study`(study) 두 개로 제한. 같은
`.env`·호스트 포트·Google OAuth callback을 공유하므로 한 번에 한 환경만 기동한다.

## 실제 실행한 명령과 결과 (구현 중 안전 검사)

| 명령 | 결과 |
|---|---|
| `powershell -NoProfile -File scripts/tests/Test-Use-JumongData.ps1` | **모든 검사 통과, exit 0** (파싱·필수 인자·ValidateSet·잘못된 대상 거부·금지 명령 부재·양방향 `-WhatIf` 순서) |
| `powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study -WhatIf` | exit 0. 출력: `stop stock-pro` → `up -d --build stock-pro-study`, "무변경" 명시. Docker 미호출 |
| `powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy -WhatIf` | exit 0. 출력: `stop stock-pro-study` → `up -d --build stock-pro`, "무변경" 명시. Docker 미호출 |
| `git diff --check` (작업 트리) | 공백 오류 없음 |
| `git status --short -- backend docker-compose.yml .env .env.example` | 변경 없음(빈 출력) |

### 인코딩 메모(미실행 아님)

Windows PowerShell 5.1은 BOM 없는 `.ps1`을 ANSI 코드페이지로 읽어 한글이 깨지므로, 두 `.ps1`
파일은 **UTF-8 with BOM**으로 저장했다. 비밀값·`.env` 값/길이/마스킹 값은 어디에도 출력·기록하지
않았다.

## 미실행 항목 (이번 범위에서 수행하지 않음)

- 실제 로컬 환경 전환, 새 `stock-pro-study` DB 생성, 기존 서비스 중지, 실제 Google 로그인, 실제 pykrx
  일봉 수집은 **하지 않았다.** `-WhatIf` 통과는 **실제 두 DB 격리 성공이 아니다.**
- 기존 `stock-pro` DB·볼륨·사용자·계좌·주문·원장은 **읽거나 변경하지 않았다.**

## 제한과 복구

- 실제 두 환경의 데이터 격리 성공·데이터 불변성은 **후속 Codex 실환경 검증**으로만 확정된다
  (`docs/tasks/T-012-local-data-isolation.md`의 "Codex 실환경 확인" 절).
- 전환 중 대상 기동이 실패해도 스크립트는 기존 볼륨을 건드리지 않으며, 복구는 삭제 없이
  `docker compose -p <project> stop` / `up -d --build`만 사용한다. 기존 볼륨이 없으면 `legacy` 전환은
  빈 DB를 만들지 않고 중단한다.

## 범위·절차 준수

- 실제 돈·실제 증권계좌·실주문·자동매매 경로를 추가하지 않았다.
- `down -v`·`volume rm`·`system prune`·`DROP`·`TRUNCATE`·계좌/주문/원장 변경 경로가 스크립트·문서에
  없음을 테스트로 확인했다.
- push·PR·`dev` 병합은 하지 않았다. 문서·도구·검사 파일만 논리적으로 커밋했다(해시는 최종 보고).
