"""T-013 일봉 차트 데이터·좌표 계산(서버 렌더링 SVG용).

- 저장된 `DailyPrice`만 읽는다. pykrx·외부 네트워크를 호출하지 않고 빈 날짜를 보간하지 않는다.
- 승인된 `MarketDataCollectionRun`에 연결된 비조정 pykrx 행만 신뢰한다. 연결이 없거나
  출처·종목·기간이 불일치하면 차트·등락 계산에서 제외하되 원본 행을 수정·삭제하지 않는다.
- 좌표는 고정 viewBox 기준으로 Django가 계산한다. 0행·1행·보합·0거래량에도 0으로 나누지 않는다.
"""

from .models import DailyPrice, MarketDataCollectionRun

DATA_SOURCE = "pykrx"
MAX_ROWS = 120

# SVG 고정 viewBox(반응형은 CSS width:100%로 처리, 픽셀값은 테스트에 고정하지 않는다).
_W, _H = 760, 420
_PL, _PR = 56, 16  # 좌(가격축 라벨)·우 여백
_PRICE_TOP, _PRICE_H = 16, 240
_VOL_TOP, _VOL_H = 284, 90
_PRICE_BOTTOM = _PRICE_TOP + _PRICE_H
_VOL_BOTTOM = _VOL_TOP + _VOL_H
_PLOT_W = _W - _PL - _PR


def _state(delta: int) -> str:
    if delta > 0:
        return "positive"
    if delta < 0:
        return "negative"
    return "neutral"


def verified_rows(ticker: str, limit: int = MAX_ROWS) -> list[dict]:
    """승인된 수집 실행에 연결된 비조정 저장 일봉을 거래일 오름차순으로 반환(최신 limit개).

    실행 기록(run)이 없거나 종목·출처가 다르거나 상태가 success/partial이 아니거나
    거래일이 실행 기간 밖이면 '실제 수집 근거 없음'으로 보고 제외한다. 외부 호출 없음.
    """
    runs = {
        r["run_id"]: (r["from_date"], r["to_date"])
        for r in MarketDataCollectionRun.objects.filter(
            ticker=ticker, data_source=DATA_SOURCE, status__in=["success", "partial"]
        ).values("run_id", "from_date", "to_date")
    }
    rows = []
    prices = DailyPrice.objects.filter(
        ticker=ticker, adjusted=False, data_source=DATA_SOURCE
    ).order_by("trade_date", "id")
    for p in prices:
        window = runs.get(p.collection_run_id)
        if window is None:
            continue
        frm, to = window
        if not (frm <= p.trade_date <= to):
            continue
        rows.append(
            {
                "ticker": p.ticker, "trade_date": p.trade_date,
                "open_price": p.open_price, "high_price": p.high_price,
                "low_price": p.low_price, "close_price": p.close_price,
                "volume": p.volume, "data_source": p.data_source,
                "collected_at": p.collected_at, "collection_run_id": p.collection_run_id,
            }
        )
    return rows[-limit:] if limit else rows


def latest_change(rows: list[dict]) -> dict | None:
    """마지막 저장 거래일 요약과 직전 저장 거래일 대비 종가 변화를 계산한다.

    행이 없으면 None, 한 행이면 변화율 계산 불가(computable=False).
    """
    if not rows:
        return None
    last = rows[-1]
    summary = {
        "trade_date": last["trade_date"], "close_price": last["close_price"],
        "data_source": last["data_source"], "collected_at": last["collected_at"],
        "prev_trade_date": None, "change": None, "change_pct": None,
        "state": "neutral", "computable": False,
    }
    if len(rows) >= 2:
        prev = rows[-2]
        delta = last["close_price"] - prev["close_price"]
        summary.update(
            prev_trade_date=prev["trade_date"], change=delta,
            change_pct=(delta / prev["close_price"] * 100.0) if prev["close_price"] else None,
            state=_state(delta), computable=True,
        )
    return summary


def build_chart(rows: list[dict]) -> dict | None:
    """표시 행의 OHLC·거래량을 고정 viewBox 좌표로 변환한다(0행이면 None).

    가격 y축은 최저 저가~최고 고가. 같은 값만 있으면(보합) 중앙에 그려 0으로 나누지 않는다.
    거래량 최대가 0이면 막대 높이는 0이다. 없는 거래일을 만들어 넣지 않고 저장 순서대로 둔다.
    """
    n = len(rows)
    if n == 0:
        return None

    pmin = min(r["low_price"] for r in rows)
    pmax = max(r["high_price"] for r in rows)
    span = pmax - pmin
    vmax = max(r["volume"] for r in rows)
    slot = _PLOT_W / n
    body_w = max(slot * 0.6, 1.0)

    def y_price(v: int) -> float:
        if span == 0:
            return _PRICE_TOP + _PRICE_H / 2
        return _PRICE_TOP + (pmax - v) / span * _PRICE_H

    def vol_h(v: int) -> float:
        return 0.0 if vmax == 0 else v / vmax * _VOL_H

    candles, volumes = [], []
    for i, r in enumerate(rows):
        cx = _PL + (i + 0.5) * slot
        bx = cx - body_w / 2
        open_y, close_y = y_price(r["open_price"]), y_price(r["close_price"])
        body_top = min(open_y, close_y)
        body_h = max(abs(open_y - close_y), 1.0)  # 보합도 보이도록 최소 높이 1
        state = _state(r["close_price"] - r["open_price"])
        candles.append(
            {
                "trade_date": r["trade_date"], "cx": round(cx, 2),
                "body_x": round(bx, 2), "body_y": round(body_top, 2),
                "body_w": round(body_w, 2), "body_h": round(body_h, 2),
                "high_y": round(y_price(r["high_price"]), 2),
                "low_y": round(y_price(r["low_price"]), 2),
                "state": state,
                "open_price": r["open_price"], "high_price": r["high_price"],
                "low_price": r["low_price"], "close_price": r["close_price"],
            }
        )
        h = vol_h(r["volume"])
        volumes.append(
            {
                "x": round(bx, 2), "y": round(_VOL_BOTTOM - h, 2),
                "w": round(body_w, 2), "h": round(h, 2),
                "state": state, "volume": r["volume"],
            }
        )

    if span == 0:
        y_ticks = [{"y": round(_PRICE_TOP + _PRICE_H / 2, 2), "label": f"{pmax:,}"}]
    else:
        mid = (pmax + pmin) // 2
        y_ticks = [
            {"y": _PRICE_TOP, "label": f"{pmax:,}"},
            {"y": round(_PRICE_TOP + _PRICE_H / 2, 2), "label": f"{mid:,}"},
            {"y": _PRICE_BOTTOM, "label": f"{pmin:,}"},
        ]

    return {
        "width": _W, "height": _H,
        "price_top": _PRICE_TOP, "price_bottom": _PRICE_BOTTOM,
        "vol_top": _VOL_TOP, "vol_bottom": _VOL_BOTTOM,
        "plot_left": _PL, "plot_right": _W - _PR,
        "candles": candles, "volumes": volumes, "y_ticks": y_ticks,
        "pmin": pmin, "pmax": pmax, "vmax": vmax,
        "first_date": rows[0]["trade_date"], "last_date": rows[-1]["trade_date"],
    }
