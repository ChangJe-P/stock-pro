# Claude Code 구현 요청: T-013 관심 종목·실제 일봉 차트

현재 브랜치가 `codex/charts`인지 먼저 확인하고 **그 브랜치에서만** 구현해. Codex는 T-012 실사용 검증을 기록하고 T-013 명세·Skill·이 프롬프트를 준비했다. 서비스 코드는 아직 구현하지 않았다. push·PR 생성·병합은 하지 마.

## 먼저 읽을 것

아래를 순서대로 읽어. 충돌하면 `docs/tasks/T-013-watchlist-daily-chart.md`의 범위와 완료 기준을 따른다.

1. `AGENTS.md`, `docs/PROJECT_SPEC.md`, `docs/ENVIRONMENT.md`
2. `docs/tasks/T-013-watchlist-daily-chart.md`, `docs/UI-DESIGN-REFERENCE.md`
3. `docs/tasks/T-002-daily-market-data.md`, `docs/tasks/T-009-finance-ui-refresh.md`, `docs/tasks/T-010-google-auth-user-accounts.md`, `docs/tasks/T-011-user-virtual-trading-ui-flow.md`
4. `skills/daily-price-chart/SKILL.md`, `skills/market-data-collector/SKILL.md`
5. `C:\Users\박창제\.claude\skills\ui-ux-pro-max\SKILL.md`
6. `C:\Users\박창제\.claude\skills\frontend-design\SKILL.md`

기존 `skills/django-finance-ui/SKILL.md`는 과거 T-009 범위에서 차트를 제외한다. 이번 차트 구현 권한은 T-013 작업 문서와 새 `daily-price-chart` Skill에 한정된다. 화면 구성이나 실제 데이터의 표시 기준이 불명확하면 **추측하지 말고 Codex에 질문해**.

## 구현할 것

1. 로그인 사용자별 관심 종목 모델·migration과 `/watchlist` 목록, CSRF 보호 추가·제거 POST를 구현해. 6자리 숫자, 승인된 수집 기록과 연결된 저장 비조정 pykrx 일봉 존재, 사용자당 30개, 사용자·종목 DB 유일 제약을 지켜. 같은 종목 재추가 시 중복을 만들지 마. 타 사용자 항목은 404로 처리해.
2. 로그인 사용자의 `/stocks/<ticker>` 화면에 최신 저장 거래일 기준 최대 120행의 **실제 저장 일봉**을 날짜 오름차순으로 표시해. `DailyPrice`와 `MarketDataCollectionRun`의 출처·종목·기간·상태 연결을 확인하고, 연결이 없는 행은 차트에 쓰지 마. 화면 조회가 pykrx·외부 네트워크를 호출하지 않도록 해.
3. Django 서버에서 OHLC·거래량 좌표를 계산해 Template SVG 캔들/거래량과 같은 데이터의 접근 가능한 HTML 표를 보여 줘. 0행, 1행, 보합, 거래량 0, 긴 날짜 공백에도 안전해야 해. 마지막 **저장** 거래일·수집 시각·비조정 여부·단위를 표시하고 실시간 가격처럼 표현하지 마.
4. 공통 navigation에 실제 관심 종목 화면을 연결하고 대시보드의 보유 종목 코드를 종목 상세에 연결해. 기존 다섯 화면과 로그인·가상 계좌·주문·손익 계산은 유지해. 알파스퀘어는 정보 구조만 참고하고 상표·문구·이미지·정확한 배치를 복제하지 마. 상승 빨강·하락 파랑·보합 중립, 부호와 텍스트를 같이 사용해.

## 절대 하지 말 것

- 실제 돈·증권계좌·실주문·자동매매, 가상 매도·주문 변경·체결 로직 변경
- pykrx 자동 수집, 다른 데이터 제공처, 실시간 가격, 가짜 시세·가짜 차트, 신뢰할 수 없는 종목명 생성
- `.env`, OAuth/KRX 비밀값, 기존 일봉·수집 기록·계좌·주문·원장 데이터의 수정·삭제·초기화
- 새 프론트엔드 프레임워크, 차트/CSS/아이콘 라이브러리, 외부 CDN·폰트·이미지, 이번 범위를 넘는 리팩터링
- 기존 JSON API 경로·응답 의미 변경, `docker compose down -v` 또는 볼륨 삭제

## 테스트와 화면 확인

구현 전에 **실패하는 의미 있는 테스트**를 추가해. 최소한 사용자 A/B 관심 목록 격리와 타인 ID 404, 중복·한도·입력·CSRF, GET 무쓰기·외부 수집 미호출, 수집 실행 연결이 없거나 불일치한 행 제외, 0/1/여러 행·보합·거래량 0, 기존 주문·대시보드 회귀를 검증해. CSS 픽셀값이나 SVG 전체 문자열을 그대로 고정하는 테스트는 만들지 마.

현재 `stock-pro-study`가 활성이고 실제 학습 기록이 있으므로 테스트용 가격·계좌·주문을 여기에 시드하거나 reset하지 마. Django 테스트 DB를 사용해. 변경한 코드를 Compose로 검사할 때는 대상 프로젝트를 **명시**하고 볼륨 삭제 명령을 사용하지 마. 실행한 명령과 실제 결과를 보고해. 예:

```powershell
docker compose -p stock-pro-study up -d --build web
docker compose -p stock-pro-study exec -T web python manage.py test trading
docker compose -p stock-pro-study exec -T web python manage.py check
docker compose -p stock-pro-study exec -T web python manage.py makemigrations --check --dry-run
git diff --check origin/dev...HEAD
```

브라우저에서 `/watchlist`, `/stocks/005930`, 기존 `/`를 1440·1024·768·375px에서 확인해. **기존 학습 DB의 저장된 4행을 읽기 전용 화면 예시로 사용할 수 있지만** 화면 검증을 위해 일봉 재수집·가상 매수·수동 체결을 다시 실행하지 마. 자동 테스트, 실제 브라우저 확인, 실행하지 못한 검증을 각각 구분해.

## 인수인계

`docs/handoffs/T-013-claude-handoff.md`에 변경 파일 전체 목록, 완료 기준별 구현 위치, 데이터 출처 판별과 제외된 행의 처리, 사용자 격리·GET 무쓰기 근거, 실행한 명령과 결과, 자동/수동 확인 범위, 제한·미해결 항목을 남겨. 비밀값·전체 연결 문자열은 기록하지 마. 논리적 커밋만 만들고 커밋 해시와 인수인계 경로를 Codex에 알려줘. **push·PR·병합은 하지 마.**
