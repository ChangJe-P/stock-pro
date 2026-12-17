"""T-013 사용자별 관심 종목 서비스.

- 로그인 사용자 소유 범위에서만 조회·추가·삭제한다. 타 사용자 항목은 존재를 노출하지 않는다.
- 숫자 6자리이며 승인된 수집 실행에 연결된 비조정 저장 일봉이 1행 이상인 종목만 추가한다.
- 외부 수집·가상 주문·현금 원장을 건드리지 않는다(가격 조회는 저장 데이터만 읽음).
"""

import re
from datetime import datetime, timezone

from django.db import IntegrityError

from . import chart
from .errors import ApiError
from .models import WatchlistEntry

_TICKER = re.compile(r"^\d{6}$")
MAX_ENTRIES = 30


def _summary(ticker: str) -> dict:
    """관심 종목 행에 붙일 마지막 저장 거래일 요약(없으면 비어 있음)."""
    rows = chart.verified_rows(ticker)
    return chart.latest_change(rows) or {}


def list_watchlist(user) -> list[dict]:
    """현재 사용자의 관심 종목을 최근 추가 순으로 반환한다."""
    entries = WatchlistEntry.objects.filter(owner=user).order_by("-created_at", "-id")
    return [
        {"entry_id": e.id, "ticker": e.ticker, "created_at": e.created_at, "summary": _summary(e.ticker)}
        for e in entries
    ]


def add_to_watchlist(user, ticker: str) -> dict:
    """입력 검증·저장 데이터 확인·한도 확인 후 추가한다(중복은 기존 항목 반환)."""
    ticker = (ticker or "").strip()
    if not _TICKER.match(ticker):
        raise ApiError(422, "종목 코드는 숫자 6자리여야 합니다.")

    existing = WatchlistEntry.objects.filter(owner=user, ticker=ticker).first()
    if existing is not None:
        return {"entry_id": existing.id, "ticker": ticker, "created": False}

    if not chart.verified_rows(ticker, limit=1):
        raise ApiError(
            404,
            "승인된 수집 기록에 연결된 저장 일봉이 없습니다. 데이터 준비 화면에서 운영자가 먼저 수집해야 합니다.",
        )

    if WatchlistEntry.objects.filter(owner=user).count() >= MAX_ENTRIES:
        raise ApiError(409, f"관심 종목은 최대 {MAX_ENTRIES}개까지 저장할 수 있습니다.")

    try:
        entry = WatchlistEntry.objects.create(
            owner=user, ticker=ticker, created_at=datetime.now(timezone.utc)
        )
    except IntegrityError:
        # 동시 추가 경쟁: 유일 제약으로 중복을 막고 기존 항목으로 돌아간다.
        entry = WatchlistEntry.objects.get(owner=user, ticker=ticker)
        return {"entry_id": entry.id, "ticker": ticker, "created": False}
    return {"entry_id": entry.id, "ticker": ticker, "created": True}


def remove_from_watchlist(user, entry_id: int) -> None:
    """소유자만 삭제한다. 타인·없는 ID는 존재를 노출하지 않는 404."""
    entry = WatchlistEntry.objects.filter(owner=user, id=entry_id).first()
    if entry is None:
        raise ApiError(404, "관심 종목을 찾을 수 없습니다.")
    entry.delete()
