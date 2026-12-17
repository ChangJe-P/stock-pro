---
id: T-013
title: 사용자별 관심 종목과 저장된 실제 일봉 차트
status: ready_for_claude
branch: codex/charts
base: origin/dev (67cf1b4)
owner: Claude Code
reviewer: Codex
depends_on: T-002, T-009, T-010, T-011, T-012
---

# T-013 사용자별 관심 종목·실제 일봉 차트

## 목적과 현재 상태

Google 로그인, 사용자별 1,000만 원 가상계좌, 운영자의 pykrx 일봉 수동 수집, 가상 매수·다음 저장 거래일 시가 수동 체결, 읽기 전용 손익 대시보드가 동작한다. T-012 학습 DB에서 `005930`의 2024-01-02~05 비조정 일봉 4건 수집과 1주 가상 체결을 실사용 확인했다(`docs/reviews/T-012-codex-review.md`). 사용자는 현재 저장된 **가격 흐름을 화면에서 볼 수 없고**, 학습할 종목을 따로 모아 둘 수도 없다.

이번 작업은 관심 종목을 **사용자별**로 저장하고, 승인된 pykrx 수집 기록에 연결된 저장 일봉을 **읽기 전용 일봉 차트**로 보여 준다. 차트 화면을 열거나 관심 종목에 추가하는 동작은 가격 수집·주문·체결을 시작하지 않는다. 실제 돈·증권계좌·실주문·자동매매와 연결하지 않는다.

## 구현 전 읽을 문서·Skill

1. `AGENTS.md`, `docs/PROJECT_SPEC.md`, `docs/ENVIRONMENT.md`
2. `docs/tasks/T-013-watchlist-daily-chart.md`, `docs/UI-DESIGN-REFERENCE.md`
3. `docs/tasks/T-002-daily-market-data.md`, `docs/tasks/T-009-finance-ui-refresh.md`, `docs/tasks/T-010-google-auth-user-accounts.md`, `docs/tasks/T-011-user-virtual-trading-ui-flow.md`
4. `skills/daily-price-chart/SKILL.md`, `skills/market-data-collector/SKILL.md`의 출처·품질 원칙
5. `C:\Users\박창제\.claude\skills\ui-ux-pro-max\SKILL.md`
6. `C:\Users\박창제\.claude\skills\frontend-design\SKILL.md`

기존 `skills/django-finance-ui/SKILL.md`는 **차트를 범위 밖**으로 두는 과거 UI 작업용이다. T-013의 차트 허용 범위는 이 작업 문서와 `skills/daily-price-chart/SKILL.md`를 따른다. 화면 구성·데이터 표시 기준이 여기에도 없으면 구현 전에 Codex에 질문한다.

## 확정한 제품 규칙

### 1. 관심 종목은 로그인 사용자별 목록

- 새 `WatchlistEntry`는 사용자와 숫자 6자리 종목 코드, 추가 시각만 저장한다. 사용자·종목 쌍은 DB 유일 제약을 둔다. 다른 사용자의 목록은 읽거나 변경할 수 없다.
- 로그인 사용자만 `GET /watchlist`에서 **자기 목록**을 본다. `POST /watchlist/add`는 CSRF 보호와 서버 입력 검증으로 숫자 6자리 코드만 받는다. **승인된 수집 실행에 연결된 비조정 저장 일봉이 최소 1행 있는 종목**만 추가한다. 저장 데이터가 없으면 외부 조회 없이 이유와 `/setup` 수동 수집 안내를 보여 준다.
- 사용자당 최대 30개. 이미 추가한 종목은 중복 행을 만들지 않고 기존 목록으로 돌아간다. `POST /watchlist/<entry_id>/remove`는 소유자만 삭제할 수 있고 타인의 ID는 존재 여부를 노출하지 않는 404를 반환한다. 성공한 POST는 303으로 목록으로 이동한다.
- 목록은 최근 추가 순으로 표시한다. 각 종목에는 **마지막 저장 거래일·종가·출처·수집 시각**을 표시한다. 두 개 이상의 저장 거래일이 있을 때에만 `직전 저장 거래일 대비` 종가 변화액·변화율을 계산하고 두 거래일을 함께 표시한다. 한 행이면 변화율을 `계산 불가`로 표시한다. `오늘 시세`, `전일 대비`, `실시간`이라고 쓰지 않는다.
- 종목명·검색 추천·실시간 시세를 제공하지 않는다. 신뢰할 수 있는 종목명 데이터가 아직 없으므로 코드를 그대로 표기한다. 관심 종목 추가·삭제는 **가상 주문이나 현금 원장에 영향을 주지 않는다**.

### 2. 종목 상세와 비조정 일봉 차트

- `GET /stocks/<ticker>`는 로그인 사용자라면 누구나 접근할 수 있는 저장 공용 일봉 상세다. 숫자 6자리 외 값은 404. 관심 종목에 넣지 않았어도 볼 수 있다.
- 가격은 기존 `DailyPrice`의 `adjusted=False`, 승인된 `pykrx` 출처를 사용한다. 해당 행의 `collection_run_id`가 `MarketDataCollectionRun`에 실제로 존재하며, 실행 종목·기간·출처가 행과 일치하고 상태가 `success` 또는 유효 행이 있는 `partial`이어야 한다. 연결이 없거나 불일치한 행은 **실제 수집 근거가 없는 데이터**로 취급해 차트·등락 계산에서 제외하고, 데이터를 조용히 바꾸거나 지우지 않는다. 이 규칙은 legacy 환경의 테스트 시드가 실제 학습 데이터처럼 보이는 위험을 줄인다.
- 최신 **저장 거래일 기준 최대 120행**을 조회해 날짜 오름차순으로 그린다. 0행이면 차트 대신 `검증 가능한 저장 일봉 없음`과 `/setup` 수동 수집 안내를 표시한다. 1행이면 한 봉을 표시하고 변화율은 계산하지 않는다. 기준 거래일과 마지막 수집 시각을 명시해 최신·실시간이라고 암시하지 않는다. 서로 다른 실행에서 수집된 행이 섞이면 행별 출처·수집 시각을 표에서 구분한다.
- Django 서버가 좌표·축 범위를 계산해 **SVG 일봉 캔들(시가·고가·저가·종가)과 별도 거래량 막대**를 렌더링한다. 캔들 색은 T-009의 한국 주식 화면 규칙인 **상승 빨강·하락 파랑·보합 중립**을 따른다. 색상과 함께 숫자·부호·텍스트를 둔다. 가격 축은 표시 행의 최저 저가~최고 고가를 바탕으로 하고, 같은 가격만 있거나 거래량이 0이어도 0으로 나누지 않는다. x축 간격은 저장된 거래일 순서임을 표시하고 없는 거래일을 만들어 넣지 않는다.
- SVG에 한국어 제목·설명을 연결하고, 같은 실제 OHLCV 값을 읽을 수 있는 semantic HTML 표를 함께 제공한다. 표에는 거래일, 시가·고가·저가·종가(원), 거래량(주), 출처·수집 시각을 둔다. `<svg>`/표의 값은 escape하며 사용자 입력을 SVG 코드로 직접 삽입하지 않는다. 모바일에서는 차트와 표의 핵심 정보가 375px에서도 읽힌다.
- 종목 상세에는 자기 관심 종목에 대한 추가/제거 조작만 보여 줄 수 있다. 차트 자체는 가격 수집·가상 매수·체결 버튼이 아니며 `GET`은 DB 쓰기나 pykrx 호출을 하지 않는다.

### 3. 기존 화면 연결

- 공통 navigation에 실제 동작하는 `관심 종목` 화면을 추가하고 현재 화면은 `aria-current="page"`로 표시한다. 대시보드의 보유 종목 코드에서 종목 상세로 이동할 수 있게 한다. 기존 다섯 화면·로그아웃·CSRF·사용자별 계좌 격리·대시보드 계산은 유지한다.
- 주몽의 밝은 금융 화면과 T-009 색상 토큰을 유지한다. 알파스퀘어는 정보 밀도와 탐색 흐름만 참고하며 상표·문구·이미지·정확한 화면 배치를 복제하지 않는다. 외부 CDN·폰트·차트/CSS/아이콘 라이브러리, 새 프론트엔드 프레임워크는 추가하지 않는다. Django Template·static CSS·semantic HTML·서버 렌더링 SVG로 구현한다. 이 작업에는 JavaScript가 필요하지 않다.

## 데이터·보안 경계

- 허용 DB 변경은 관심 종목 모델의 **새 migration**뿐이다. 기존 일봉·수집 기록·사용자·계좌·주문·원장 테이블과 금액 계산은 변경하지 않는다. 별도 데이터 소스, pykrx 자동 호출, 시장 시세 캐시·스케줄러를 추가하지 않는다.
- 모든 HTML POST는 CSRF 보호, 로그인 필수, 사용자 소유 범위 적용. 가격 GET은 모든 로그인 사용자에게 공용이지만 관심 종목 목록과 변경은 사용자별이다. 비밀값·OAuth code/state·KRX 자격증명·전체 DB 연결 문자열은 화면, 로그, 테스트 출력, 문서에 남기지 않는다.
- 현재 활성 로컬 Compose 프로젝트는 `stock-pro-study`이고 실제 학습 기록이 있다. 구현·테스트 중 이 DB를 reset하거나 시드하지 않는다. 자동 테스트는 Django 테스트 DB를 사용한다. `docker compose down -v`, 볼륨 삭제, 기존 계좌·주문·원장 변경 금지.

## 제외 범위

- 실제 돈·계좌·실주문·자동매매, 가상 매도, 주문 변경·취소, 투자 추천
- 실시간·장중 가격, 자동 수집, 데이터 제공처 추가, 종목명 API, 검색 자동완성
- 이동평균·지표·AI 예측, 사용자 메모·알림, 범위 선택 UI, 차트 드래그/줌
- 다계좌, Notion API, OAuth/KRX 설정·`.env`, 기존 JSON API 계약 변경

## 예상 변경 파일

| 영역 | 예상 파일 |
|---|---|
| 모델·migration | `backend/trading/models.py`, 새 `backend/trading/migrations/0003_*.py` |
| 조회·차트 계산 | 새 `backend/trading/watchlist.py` 또는 범위가 같은 서비스 모듈, 새 `backend/trading/chart.py` |
| 화면·경로 | `backend/trading/views.py`, `backend/jumong/urls.py`, `backend/templates/trading/base.html`, `dashboard.html`, 새 `watchlist.html`·`stock_detail.html` |
| 스타일·테스트 | 기존 `backend/trading/static/trading/dashboard.css`, `backend/trading/tests.py` 또는 관련 테스트 모듈 |
| 인수인계 | `docs/handoffs/T-013-claude-handoff.md` |

필요한 최소 파일만 변경한다. 파일명은 기존 구조에 맞춰 조정할 수 있으나 범위를 넓히지 않는다.

## 구현·검증 순서

1. 기존 모델·수집 기록·URL·템플릿을 읽고 승인된 실제 수집 행의 판별 규칙을 작은 서비스 함수로 먼저 고정한다. **검증 가능한 일봉 0/1/여러 행**, 일치하지 않는 실행 기록, 보합·0거래량, 수집일 간격을 테스트한다.
2. 관심 종목 모델·migration과 사용자별 목록/추가/제거 테스트를 만든다. 중복·30개 한도·타 사용자 ID 404·비로그인·CSRF·GET 무쓰기·외부 호출 없음이 필요하다.
3. 관심 종목·종목 상세 템플릿과 서버 렌더링 SVG를 구현한다. 출처·기준일·단위·빈 상태를 표시하고 기존 대시보드·주문 화면을 유지한다.
4. 테스트 DB에서 전체 Django 테스트, `check`, migration dry-run, `git diff --check`를 실행한다. 1440·1024·768·375px에서 빈 상태와 4행 이상의 실제 저장 일봉 화면을 확인하되, **학습 DB의 계좌·주문·원장·일봉을 테스트 목적으로 변경하지 않는다**. 브라우저 수동 확인과 자동 테스트를 구분해 기록한다.

권장 명령(현재 학습 프로젝트가 켜져 있을 때, 테스트 DB 사용):

```powershell
docker compose -p stock-pro-study up -d --build web
docker compose -p stock-pro-study exec -T web python manage.py test trading
docker compose -p stock-pro-study exec -T web python manage.py check
docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run
git diff --check origin/dev...HEAD
```

## 완료 기준

1. 로그인 사용자가 자기 관심 종목만 최대 30개 저장·조회·제거하고, 다른 사용자의 목록·ID에 접근할 수 없다.
2. 관심 종목과 종목 상세는 승인된 수집 실행에 연결된 저장 비조정 pykrx 일봉만 읽는다. 화면 GET과 목록 POST가 외부 수집·주문·원장 쓰기를 하지 않는다.
3. 최대 120개 실제 거래일의 OHLC·거래량 SVG와 동등한 표가 기준일·단위·출처·수집 시각을 제공하며 0/1행·보합·0거래량에도 안전하다.
4. 기존 다섯 화면, Google 로그인, 사용자별 가상계좌, 다음 거래일 시가 수동 체결, 대시보드 손익 계산, 기존 JSON API 계약이 유지된다.
5. 전체 Django 테스트·`check`·migration dry-run·diff check 결과와 실제 브라우저 확인 범위를 인수인계에 정직하게 기록한다.

## Claude 완료 보고

`docs/handoffs/T-013-claude-handoff.md`에 변경 파일 전체 목록, 완료 기준별 구현 위치, 실행 명령과 결과, 자동 테스트/브라우저 확인의 구분, 출처 검증·사용자 격리 근거, 가정·제한·미해결 사항을 적는다. 비밀값은 쓰지 않는다. 기능 브랜치에서 논리적 커밋만 만들고 **push·PR 생성·병합은 하지 않는다**.
