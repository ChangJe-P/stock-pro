---
task_id: T-012
branch: codex/isolation
base: origin/dev (7875b85)
reviewed_head: 4bf95b1
status: approved
reviewed_at: 2026-12-03
---

# T-012 Codex 재검토

## 검토 범위

`docs/handoffs/T-012-claude-handoff.md`, 작업 명세, `origin/dev...HEAD`의 변경 파일과 수정 커밋 `f37cc0f`·`4bf95b1`, PowerShell 검사, 실제 Docker 전환 결과를 대조했다. 변경은 전환 스크립트·검사·문서에 한정된다. Django 서비스 코드, migration, Compose 설정, `.env`는 바뀌지 않았다. 비밀값은 읽거나 기록하지 않았다.

## 이전 지적 사항 재확인

| 이전 판정 | 수정 결과 |
|---|---|
| P1: legacy 볼륨 누락 시 새 빈 DB를 만들 수 있는 `up` 명령 안내 | 해결. 누락 시 전환을 중단하고 볼륨·Docker 컨텍스트·백업 확인만 안내한다. 가이드와 회귀 검사에도 반영됐다. |
| P2: 복구 명령이 실행 위치에 의존 | 해결. 전환·복구용 `stop`에 저장소 Compose 파일을 `-f`로 지정하고, 재실행은 저장소 루트에서 하도록 안내한다. |
| P2: 기동 직후 웹 정상이라고 단정하고 호스트를 고정 | 해결. Compose 종료 코드 0과 웹·DB 상태 확인을 구분하고, 스크립트 메시지의 `localhost` 고정을 제거했다. |

새로 확인된 P0~P2 문제는 없다.

## 독립 실행 결과

| 검사 | 결과 |
|---|---|
| `git diff --check origin/dev...HEAD` | 통과, 공백 오류 없음 |
| `powershell -NoProfile -File scripts/tests/Test-Use-JumongData.ps1` | 모든 검사 통과, exit 0. 제한된 셸의 PowerShell `AuthorizationManager` 거부 때문에 권한 있는 로컬 실행으로 확인했다. |
| `-Target study -WhatIf`, `-Target legacy -WhatIf` | 각각 exit 0. `stock-pro stop → stock-pro-study up`, 역방향 `stock-pro-study stop → stock-pro up` 출력. Docker 변경 없음. |
| 전환 전 기존 DB | 사용자 1, 계좌 1, 주문 4, 현금 원장 3, 원장 금액 합계 9,856,975원, 일봉 4. 기존 볼륨 `stock-pro_postgres-data`. |
| 실제 `-Target study` | exit 0. 기존 컨테이너 중지 후 별도 `stock-pro-study_postgres-data` 생성. 새 DB 사용자·계좌·주문·원장·일봉 모두 0. `/health`는 `status=ok`, `database=connected`. |
| 실제 `-Target legacy` | exit 0. 기존 볼륨 확인 후 복귀. 사용자 1, 계좌 1, 주문 4, 원장 3, 합계 9,856,975원, 일봉 4로 전환 전과 동일. `/health` 정상. 학습용 볼륨은 남고 컨테이너만 중지됨. |

`stop`과 재기동 과정에서 기존 DB의 일반 동작에 따른 내부 기록까지 바이트 단위로 비교한 것은 아니다. 사용자·계좌·주문·원장·일봉의 건수와 원장 금액 합계는 동일하다.

## 완료 기준 판정

| 기준 | 판정 | 근거 |
|---|---|---|
| 기존 데이터 보존 및 별도 빈 학습 DB | 충족 | 두 프로젝트의 볼륨 이름·레이블이 다르고, 학습 DB가 비어 있으며, 복귀 후 기존 기록의 건수·합계가 같다. |
| 안전한 전환·복귀·미리보기 | 충족 | 양방향 `-WhatIf`와 실제 양방향 실행 모두 성공. 스크립트에 볼륨 삭제·초기화 명령 없음. |
| 누락된 기존 볼륨에서 빈 DB 생성 방지 | 코드·안내 충족 | 대상 `legacy`에서 레이블 사전 검사를 하고 누락 시 `up` 전에 중단하도록 구현. 실제 기존 볼륨을 제거해 실패 경로를 시험하지는 않았다. |
| 사용 가이드와 인수인계, 범위 준수 | 충족 | 변경 파일·미실행 항목을 인수인계에 명시. 서비스 코드·비밀값·실제 주문 기능 변경 없음. |

## 남은 실사용 검증

학습 DB에서 실제 Google 로그인, `/setup`의 사용자별 빈 화면, 사용자 명시적 10,000,000원 가상계좌 시작, pykrx 실일봉 수집, 가상 매수·다음 거래일 시가 수동 체결·대시보드 수익률까지는 이번 검토에서 실행하지 않았다. 빈 DB 생성과 `/health` 성공을 그 전체 흐름의 통과로 표현하지 않는다. 학습을 시작할 때 사용자가 직접 계좌를 생성하고 이 흐름을 확인하면 된다. 현재 활성 환경은 기존 `stock-pro`이며 학습용 프로젝트는 중지 상태다.

## 병합 판단

**T-012 도구·문서 구현은 승인 가능.** 이전 P1·P2는 해결됐고 실제 양방향 전환으로 데이터 분리와 기존 기록 보존을 확인했다. 사용자별 학습·수집·거래 흐름은 후속 실사용 확인 항목이다. 이 검토에서는 리뷰 문서만 수정하며 push·PR·병합은 하지 않는다.
