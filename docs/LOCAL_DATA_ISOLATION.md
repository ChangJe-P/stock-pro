# 로컬 검증 데이터와 학습 데이터 분리 (T-012)

이 문서는 **기존 로컬 데이터를 지우지 않고** 깨끗한 학습용 데이터베이스로 전환하는 방법을 비전공자도
따라 할 수 있게 설명합니다. 모든 계좌·현금·주문은 **가상**이며 실제 증권계좌·실제 돈·결제·실주문과
무관합니다.

## 왜 분리하나요?

초기 통합 검증(T-004) 때 `005930`의 다음 거래일 시가를 **직접 입력(시드)** 해 1,001원으로 체결한 가상
매수 주문과 현금 원장이 현재 로컬 DB에 남아 있습니다. 이후 2026-12-03에 실제 pykrx로 같은 날의
`005930` 시가 78,500원·종가 77,000원을 저장하자, 과거의 1,001원 주문과 실제 종가가 대시보드에서 합쳐져
`005930` 수익률이 **+7,589.75%** 처럼 표시됐습니다. 계산은 맞지만 현실적인 학습 성과가 아닙니다.

과거 기록을 지우거나 고치는 대신, 기존 데이터는 그대로 보존하고 **빈 DB로 새 학습을 시작**합니다.

## 두 환경의 분리 단위

하나의 `docker-compose.yml`을 **서로 다른 Compose 프로젝트 이름**으로 실행합니다. 프로젝트가 다르면
PostgreSQL 볼륨·컨테이너·네트워크가 분리됩니다.

| 환경 | Compose 프로젝트 | 내용 | 용도 |
|---|---|---|---|
| 기존(legacy) | `stock-pro` | 기존 사용자·가상계좌·주문·현금 원장·일봉 | 과거 검증 기록 보존 |
| 학습(study) | `stock-pro-study` | 비어 있는 새 DB | 앞으로의 실제 일봉 학습 |

- **DB 볼륨**: 프로젝트별로 이름이 다른 named volume을 씁니다(예: `stock-pro_postgres-data`,
  `stock-pro-study_postgres-data`). 서로 데이터를 공유하지 않습니다.
- **로그인 데이터**: 같은 Google 계정으로 로그인해도, 사용자·세션·계좌는 **각 DB 안에만** 존재합니다.
  학습 환경에서는 로그인 후 `/setup`에서 **직접** 새 가상계좌를 시작해야 합니다.

### 같은 포트라서 동시에 켜지 않습니다

두 환경은 현재 `.env`의 **같은 호스트 포트와 같은 Google OAuth callback**(`http://localhost:3000/...`)을
공유합니다. 그래서 **한 번에 하나만** 실행합니다. 전환 도구가 자동으로 "다른 쪽 `stop` → 대상 `up`"
순서로 바꿔 줍니다.

> 참고: `docker-compose.yml`의 `web.env_file: .env`가 컨테이너 설정을 공급합니다. `--env-file`로 다른
> 파일만 지정한다고 해서 컨테이너의 비밀값 공급이 바뀌지 않습니다. 이번 분리는 **기존 `.env` 하나**를
> 그대로 재사용하며, 두 프로젝트에 OAuth 비밀값을 복제하지 않습니다.

## 전환 도구

Windows PowerShell 스크립트 [`scripts/Use-JumongData.ps1`](../scripts/Use-JumongData.ps1)를 씁니다.
`-Target`은 필수이고, `-WhatIf`는 **아무 것도 바꾸지 않는 미리보기**입니다.

### 1) 미리보기 (아무 것도 바뀌지 않음)

```powershell
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study -WhatIf
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy -WhatIf
```

어떤 프로젝트를 `stop`하고 어떤 프로젝트를 `up -d --build`할지만 출력합니다. Docker·DB·볼륨·`.env`를
호출하지 않습니다.

### 2) 학습 환경으로 전환

```powershell
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study
```

`stock-pro`를 `stop`한 뒤 `stock-pro-study`를 새로 빌드·기동합니다. 처음 전환하면 빈 DB가 만들어지고
Django migration이 적용됩니다.

### 3) 기존 환경으로 복귀

```powershell
powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target legacy
```

`stock-pro-study`를 `stop`한 뒤 `stock-pro`를 다시 기동합니다. 이때 스크립트는 **기존 `stock-pro`의
`postgres-data` 볼륨이 Docker 레이블로 실제 존재하는지** 먼저 확인하고, 없으면 **빈 기존 DB를 만들지
않고 중단**합니다(기존 데이터를 실수로 비우지 않기 위함).

## 전환 후 할 일 (학습 환경)

1. 상태 확인: 브라우저에서 `http://localhost:3000/health` → `{"status":"ok","database":"connected"}`.
2. Google 로그인: 기존 `openid`·`email`·`profile` 권한만 사용합니다.
3. 계좌 시작: `/setup`에서 **직접** `가상 학습 계좌 시작`을 눌러 10,000,000원 가상계좌를 만듭니다.
   (자동으로 계좌·주문·원장을 복사하거나 시드하지 않습니다.)
4. 일봉 수집: 운영자(초기 소유자)만 `/setup`에서 학습할 종목·기간의 **실제 pykrx 일봉**을 수동으로
   수집합니다. 검증용 가격을 직접 시드하지 않습니다.
5. 가상 매수 → `/orders`에서 다음 거래일 시가로 수동 체결 → 대시보드에서 수익률을 복기합니다.

## 볼륨 확인 (이름·프로젝트만, 값은 보지 않음)

```powershell
docker volume ls --filter "label=com.docker.compose.project=stock-pro"
docker volume ls --filter "label=com.docker.compose.project=stock-pro-study"
```

두 명령이 **서로 다른 볼륨 이름**을 보이면 환경이 분리된 것입니다. 볼륨 **내용(데이터·비밀값)** 은 보지
않습니다.

## 문제 해결·안전 복구

- **Docker가 꺼져 있음 / `docker`를 못 찾음**: 스크립트가 기존 DB를 건드리지 않고 안전하게 실패합니다.
  Docker Desktop을 실행한 뒤 다시 시도하세요.
- **`.env` 없음**: 실제 전환을 중단합니다(존재만 확인하며 내용은 읽지 않습니다). 루트에 `.env`를 둔 뒤
  다시 시도하세요.
- **legacy 볼륨 없음**: 빈 기존 DB를 자동으로 만들지 않고 중단합니다. **새로 만드는 명령(`up` 등)을
  실행하지 마세요** — 빈 볼륨이 생기면 과거 기록이 복구된 것으로 오해할 수 있습니다. 대신 볼륨 이름을
  확인하고(`docker volume ls --filter "label=com.docker.compose.project=stock-pro"`), 백업·다른 Docker
  컨텍스트/엔진을 쓰고 있지 않은지 점검하세요. 기존 볼륨을 **확인한 뒤에만** 전환을 다시 시도합니다.
- **대상 기동 실패**: 스크립트가 현재 상태와 복구 안내를 출력합니다. 복구는 삭제 없이, **저장소 루트에서
  전환 스크립트를 다시 실행**하는 방식을 권장합니다(스크립트가 `-f`로 이 저장소의 compose 파일을 쓰고
  legacy 전환 전 볼륨을 확인합니다):
  ```powershell
  powershell -NoProfile -File scripts/Use-JumongData.ps1 -Target study   # 또는 -Target legacy
  ```
  실행 중인 대상 컨테이너만 멈추려면(데이터 보존), 저장소 루트에서 compose 파일을 명시해 `stop`만 씁니다:
  ```powershell
  docker compose -p <project> -f docker-compose.yml stop
  ```

## 하지 말아야 할 것

- `docker compose down -v`, `docker volume rm`, `docker system prune`, `DROP`/`TRUNCATE`,
  계좌·주문·원장 삭제·초기화. 이 프로젝트의 데이터 보존 절차에서는 **named volume을 삭제하지 않습니다.**
- 비밀값·OAuth code/state·KRX 자격증명·전체 연결 문자열·`.env` 값/길이/마스킹 값 출력.
- 실제 증권계좌·실제 돈·실주문·자동매매 연결.
