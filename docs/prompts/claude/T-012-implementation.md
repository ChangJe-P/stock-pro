# Claude Code 구현 요청: T-012 로컬 검증·학습 데이터 분리

`codex/isolation` 브랜치에서만 구현하고 테스트해. push, PR 생성, `dev` 병합은 하지 마. 이번 작업은 **기존 DB를 지우지 않고 별도 학습용 PostgreSQL 볼륨으로 전환하는 로컬 도구·문서**다. 서비스 기능과 가상 주문 계산은 바꾸지 마.

## 먼저 읽을 것

1. `AGENTS.md`
2. `docs/PROJECT_SPEC.md`
3. `docs/ENVIRONMENT.md`
4. `docs/tasks/T-012-local-data-isolation.md`
5. `docs/superpowers/plans/2026-12-03-local-data-isolation.md`
6. `docs/handoffs/T-004-claude-handoff.md`의 실제 DB 직접 시드 기록
7. `skills/user-owned-virtual-account/SKILL.md`
8. `docker-compose.yml`, `README.md`, `.gitignore`

작업 문서와 일반 지침이 충돌하면 T-012의 범위·완료 기준을 우선해. 불명확한 기존 프로젝트/볼륨 식별, 데이터 보존 또는 Google OAuth 동작은 추측해서 수정하지 말고 Codex에 질문해. 루트 `.env`의 **내용은 열지 말고 존재 여부만** 확인해. Git에 포함된 `.env.example`은 변수 이름 참고용으로만 읽어도 된다.

## 구현 범위

1. `scripts/Use-JumongData.ps1`을 작성해. `-Target legacy|study`가 필수이고 `-WhatIf`는 Docker를 전혀 호출하지 않는 무변경 미리보기여야 한다. 실제 실행은 `stock-pro`와 `stock-pro-study` 사이에 다른 쪽을 `stop`한 뒤 대상만 `up -d --build`한다. 동일 `.env`·호스트 포트·OAuth callback을 쓰므로 동시에 기동하지 않는다.
2. 기존 환경으로 복귀할 때는 `stock-pro`와 `postgres-data`의 Docker 볼륨 레이블이 있는지 확인해. 없으면 빈 기존 DB를 생성하지 말고 안전하게 실패해. Docker/Compose 또는 `.env`가 없을 때도 기존 DB에 손대지 않고 실패해. 명령은 배열 인자로 실행하고 `Invoke-Expression` 같은 문자열 실행은 쓰지 마.
3. `scripts/tests/Test-Use-JumongData.ps1`로 PowerShell 구문, 필수 인자, 잘못된 대상, 양방향 `-WhatIf`, 금지된 삭제 명령 부재를 검증해. 이 검사는 Docker/DB/비밀값이 없어도 실행돼야 한다. 필요 없는 외부 테스트 패키지는 추가하지 마.
4. `docs/LOCAL_DATA_ISOLATION.md`를 만들고, 현재 DB가 테스트 가격으로 오염된 이유, 두 환경의 데이터 경계, 미리보기·전환·복귀, 새 가상계좌 시작, 볼륨 확인과 실패 복구를 비전공자도 따라 할 수 있게 적어. `README.md`, `docs/ENVIRONMENT.md`에서 이 문서로 연결하고 기존 `down -v` 안내의 데이터 삭제 위험을 바로잡아.
5. `docs/handoffs/T-012-claude-handoff.md`에 변경 파일, 요구사항별 위치, 실제 실행 명령·결과, 미실행 항목, 제한·복구 방법을 남겨.

## 절대 하지 말 것

- 현재 `stock-pro` DB·볼륨·사용자·가상계좌·주문·현금 원장 삭제, 초기화, 수정, 재계산, 복사 또는 새 환경으로 import
- `docker compose down -v`, `docker volume rm`, `docker system prune`, `DROP`, `TRUNCATE`, 계좌 재설정
- 구현 중 **실제** 환경 전환, 기존 서비스 중지, 새 DB 생성, 실제 Google 로그인, 실제 pykrx 수집. 이 단계에서는 미리보기만 실행해
- Django 서비스 코드·model·migration·view·template·JSON API·`docker-compose.yml`·`.env`·OAuth/KRX 설정·패키지 변경
- 비밀값, OAuth code/state, KRX 자격증명, 전체 DB 연결 문자열, `.env` 내용·길이·마스킹 값의 출력·커밋·인수인계 기록
- 실제 증권계좌·실제 돈·실주문·자동매매 기능 추가

## 검증과 제출

계획 문서의 작업 순서를 따라 실패하는 안전 검사부터 작성하고 구현 후 통과시켜. 최소한 아래를 실제 실행해 결과를 인수인계에 적어.

```powershell
powershell -NoProfile -File scripts/tests/Test-Use-JumongData.ps1
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study -WhatIf
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy -WhatIf
git diff --check origin/dev...HEAD
git status --short
```

`-WhatIf` 통과를 **실제 두 DB 격리 성공**이라고 표현하지 마. 실제 전환과 데이터 불변성은 이후 Codex가 별도로 검증한다. 변경·생성 파일만 논리적으로 커밋하고, 커밋 해시와 인수인계 경로를 Codex에 알려줘. push·병합은 하지 마.
