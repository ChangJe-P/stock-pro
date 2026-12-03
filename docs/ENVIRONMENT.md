# 환경변수와 비밀값 관리

## 원칙

- .env는 현재 PC의 로컬 개발용 파일이며 Git에서 제외한다.
- .env.example은 변수 이름과 안전한 예시만 Git에 저장한다.
- API 키, 비밀번호, Notion 연동 토큰, 실제 계좌 정보는 코드·Docker Compose·README·테스트 fixture·커밋·인수인계 문서에 하드코딩하지 않는다.
- backend는 하나의 설정 계층에서 환경변수를 읽는다. 누락된 필수값을 임의의 기본 비밀값으로 대체하지 않는다.
- frontend에 노출되는 환경변수는 공개되어도 되는 주소·기능 플래그만 사용한다. 비밀값을 NEXT_PUBLIC 접두어 변수에 넣지 않는다.
- 로그와 오류 메시지에 키·토큰·비밀번호·전체 연결 문자열을 출력하지 않는다.
- 설정 파일이나 코드에 설명이 필요하면 주석은 한국어로 작성한다. 단, 비밀값이나 전체 연결 문자열을 주석에 적지 않는다.

## 애플리케이션·DB 설정 값

| 변수 | 용도 | 로컬 기본값 |
|---|---|---|
| APP_ENV | 실행 환경 구분(development면 Django DEBUG on) | development |
| FRONTEND_PORT | 브라우저 공개 포트(호스트) | 3000 |
| BACKEND_PORT | 컨테이너 내부 Django 포트 | 8000 |
| DJANGO_SECRET_KEY | Django 비밀 키(로컬 무작위 값, .env에만) | .env에서만 설정 |
| DJANGO_ALLOWED_HOSTS | 허용 호스트(쉼표 구분) | localhost,127.0.0.1 |
| POSTGRES_HOST | Compose 내부 DB 호스트 | db |
| POSTGRES_PORT | DB 포트 | 5432 |
| POSTGRES_DB | 로컬 개발 DB 이름 | jumong |
| POSTGRES_USER | 로컬 개발 DB 사용자 | jumong_app |
| POSTGRES_PASSWORD | 로컬 개발 DB 비밀번호 | .env에서만 설정 |

- T-005에서 단일 origin 구성으로 바뀌어 `CORS_ALLOWED_ORIGINS`는 제거했다. 화면과 JSON API는 같은 Django 서비스에서 제공된다.
- 모든 설정값은 `jumong/settings.py`(설정 계층)에서만 환경변수로 읽는다. `DJANGO_SECRET_KEY`·DB 비밀번호·전체 연결 문자열은 코드·커밋·로그·오류 응답·문서에 넣지 않는다.
- 포트·호스트·DB 자격 증명을 코드나 Compose 파일에 직접 적지 않는다.
- **로컬 데이터 보존(T-012)**: 같은 `.env`를 재사용하면서 기존 검증 데이터와 깨끗한 학습 데이터를 별도 PostgreSQL 볼륨으로 분리·복귀하려면 [로컬 데이터 분리 가이드](LOCAL_DATA_ISOLATION.md)와 전환 도구 `scripts/Use-JumongData.ps1`를 사용한다. `docker compose down -v`는 named volume을 삭제하므로 데이터 보존 절차에 쓰지 않는다.

## 시장 데이터 변수 (T-002, pykrx)

승인된 유일한 데이터 제공처는 Python 패키지 `pykrx`다. 최신 pykrx는 비조정 일봉 수집에 **KRX 로그인 인증**이 필요할 수 있다(아래 `KRX_ID`/`KRX_PW`).

| 변수 | 용도 | 로컬 값 |
|---|---|---|
| MARKET_DATA_PROVIDER | 수집 제공처 선택 | `pykrx` |
| MARKET_DATA_BASE_URL | 미사용 | 비어 있음 |
| MARKET_DATA_API_KEY | 미사용 | 비어 있음 |
| MARKET_DATA_API_SECRET | 미사용 | 비어 있음 |
| MARKET_DATA_REQUESTS_PER_MINUTE | 미사용 | 비어 있음 |

- backend는 `MARKET_DATA_BASE_URL`·`MARKET_DATA_API_KEY`·`MARKET_DATA_API_SECRET`·`MARKET_DATA_REQUESTS_PER_MINUTE`를 여전히 읽지 않으며 로그에도 남기지 않는다.
- pykrx 외 다른 제공처(KIS 등)를 위한 인터페이스·팩토리는 만들지 않는다.

## KRX 인증 변수 (T-008)

최신 pykrx는 KRX 로그인 세션을 사용하며 인증 요청에 아래 값을 쓴다. 이는 시장 데이터 인증 용도이며 실제 증권계좌·실제 주문과 무관하다.

| 변수 | 용도 | 로컬 값 |
|---|---|---|
| KRX_ID | KRX 로그인 ID | 로컬 `.env`에만 입력(비어 있으면 수집 안 함) |
| KRX_PW | KRX 로그인 비밀번호 | 로컬 `.env`에만 입력(비어 있으면 수집 안 함) |

- 실제 값은 **루트 `.env`에만** 둔다. `.env.example`·Git·인수인계·테스트 fixture·화면·로그·오류 응답에는 실제 값을 넣지 않는다.
- Django 설정 계층(`jumong/settings.py`)에서만 읽고, `trading.config`가 **존재 여부만** 판정한다. 값·길이·마스킹 값을 반환·표시·로그에 남기지 않는다.
- Docker Compose는 기존 `web.env_file: .env`로만 전달한다. `db` 등 다른 서비스에는 전달하지 않는다.
- `MARKET_DATA_PROVIDER`가 `pykrx`가 아니거나 `KRX_ID`·`KRX_PW` 중 하나라도 비어 있으면 pykrx import·로그인·외부 요청 없이 안전한 설정 오류(503)로 끝낸다.
- `.env`를 수정한 뒤에는 이미지 재빌드 없이 `docker compose up -d --force-recreate web`로 `web`만 다시 만들면 새 값이 적용된다.
- KRX 자격증명은 저장용 일봉 수집을 위한 **로컬 운영자 설정**이며, 사용자에게 입력받거나 저장·표시하지 않는다. 수집은 초기 소유자(운영자)만 실행한다(T-010).

## Google 로그인 변수 (T-010)

Google 로그인은 사용자의 학습 기록을 분리하기 위한 **신원 확인**이다. 실제 증권계좌·실제 돈·결제·실제 주문과 무관하다. 요청 권한은 `openid`·`email`·`profile`뿐이다.

| 변수 | 용도 | 로컬 값 |
|---|---|---|
| GOOGLE_OAUTH_CLIENT_ID | Google OAuth 클라이언트 식별자 | 로컬 `.env`에만 입력 |
| GOOGLE_OAUTH_CLIENT_SECRET | 서버 전용 OAuth 비밀값 | 로컬 `.env`에만 입력 |
| INITIAL_OWNER_GOOGLE_EMAIL | 기존 단일 가상계좌를 1회 연결할 본인 Google 이메일 | 로컬 `.env`에만 입력 |

- 실제 값은 **루트 `.env`에만** 둔다. `.env.example`·Git·인수인계·테스트 fixture·화면·로그·오류 응답에 넣지 않는다.
- Client ID·Secret은 Django 설정 계층의 `SOCIALACCOUNT_PROVIDERS`로만 구성하고 DB `SocialApp`에 저장하지 않는다. 값·길이·마스킹을 어떤 output에도 노출하지 않는다.
- 두 OAuth 값이 모두 있어야 로그인이 활성화된다. 하나라도 비어 있으면 `/login/`은 안전한 설정 안내만 보이고 OAuth를 시작하지 않는다.
- Google Cloud Console → OAuth 2.0 클라이언트(웹 애플리케이션)의 **승인된 리디렉션 URI**에 `http://localhost:3000/accounts/google/login/callback/`를 등록한다. 동의 화면·클라이언트 생성은 사용자가 직접 수행한다.
- `.env` 수정 뒤 `docker compose up -d --force-recreate web`로 `web`만 재생성하면 새 값이 적용된다.

### 접근 제어(T-010)

- `/health`만 비로그인 공개다. 대시보드·setup·가상계좌·원장·주문·일봉 조회/수집은 로그인 필수다.
- 비로그인 HTML은 `/login/`으로 이동하고, 비로그인 JSON API는 `401 {"detail":"로그인이 필요합니다."}`를 반환한다.
- 계좌·주문·수집 JSON 상태 변경 요청은 비로그인이면 CSRF 검사보다 먼저 `401 {"detail":"로그인이 필요합니다."}` JSON을 반환하고, 로그인 사용자의 요청은 같은 origin 세션 CSRF 토큰이 없으면 `403`이 된다. 타 사용자의 주문 ID는 존재를 밝히지 않고 404로 처리한다.

## 가상 거래 정책 변수 (T-003, 학습용 시뮬레이션 v1)

로그인 사용자별 독립 가상계좌의 최초 현금과 거래 비용 가정이다. **실제 증권사 수수료·법정 세율이 아니며 투자 조언이 아니다.** 학습용 시뮬레이션 정책 버전 v1이다.

| 변수 | 용도 | 로컬 값(v1) |
|---|---|---|
| VIRTUAL_INITIAL_CASH_KRW | 최초 계좌 적립 가상 현금(KRW 정수, 양수) | 10000000 |
| VIRTUAL_BUY_FEE_RATE | 매수 수수료율 가정(0 이상 1 미만) | 0.00015 |
| VIRTUAL_SELL_FEE_RATE | 매도 수수료율 가정(0 이상 1 미만) | 0.00015 |
| VIRTUAL_SELL_TAX_RATE | 매도 세금율 가정(0 이상 1 미만) | 0 |
| VIRTUAL_SLIPPAGE_BPS | 슬리피지 가정(0 이상 정수 bps) | 0 |
| VIRTUAL_TRADING_POLICY_VERSION | 계좌에 저장할 정책 식별자 | v1 |

- 각 값은 backend 설정 계층에서만 읽는다. 서비스 코드·테스트 fixture에 값 자체를 직접 적지 않는다.
- 누락·형식 오류·음수 현금·0 현금·음수 비율·1 이상 수수료/세금율·음수 슬리피지는 값이나 비밀값을 노출하지 않는 안전한 설정 오류로 끝난다.
- 값은 계좌 최초 생성 시 스냅샷으로 DB에 저장된다. **이후 값을 바꿔도 기존 계좌·원장 해석에는 소급 적용되지 않는다.**
- 실제 수수료·세금 자동 동기화나 정책 수정 API는 만들지 않는다(별도 승인 작업).

## 아직 값이 없는 외부 연동 변수

| 변수 | 언제 설정하는가 | 현재 상태 |
|---|---|---|
| NOTION_INTEGRATION_TOKEN | Notion 내보내기 기능을 구현할 때 | 비어 있음 |
| NOTION_ 접두어 데이터 소스 ID | 주몽 운영실 데이터베이스를 만든 뒤 | 비어 있음 |

MVP에는 증권사 계좌·주문 API 변수를 추가하지 않는다. 실제 계좌나 주문 기능은 프로젝트 범위 밖이다.

## 지금 입력할 값

- `POSTGRES_PASSWORD`만 지금 정한다. 로컬 개발 DB 전용 비밀번호이며, `.env`에만 입력한다.
- T-002에서는 `MARKET_DATA_PROVIDER=pykrx`로 둔다. pykrx는 키·주소·요청 제한이 필요 없으므로 나머지 `MARKET_DATA_` 변수는 빈 값으로 둔다.
- 향후 다른 제공처를 승인하면(별도 작업 문서 필요) 제공처 코드, 공식 API 주소, 인증키, 별도 비밀값 유무, 요청 제한을 `.env`에 입력한다.
- Notion을 바로 연동하지 않으면 `NOTION_` 변수도 빈 값으로 둔다. 연동할 때는 Internal connection의 설치 액세스 토큰과 주몽 운영실의 각 데이터 소스 ID를 입력한다.

## 구현 시 처리

- T-001은 빈 외부 API 키 때문에 Docker 기반 환경 구성이 실패하지 않아야 한다. 외부 연동 기능 자체를 아직 만들지 않기 때문이다.
- 이후 외부 연동 기능은 필요한 변수, 권한 범위, 누락 시 동작, 테스트용 가짜 값을 작업 명세에 먼저 추가한다.
- 시장 데이터 기능은 제공처·주소·필수 인증값 중 하나라도 비어 있으면 요청을 보내지 않고, 설정이 필요하다고 알려야 한다.
- API 키가 필요한 기능은 키가 비어 있으면 요청을 보내지 않고, 사용자에게 설정이 필요하다고 알려야 한다.
