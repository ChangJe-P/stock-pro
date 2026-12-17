"""T-013 테스트: 관심 종목 격리·검증, 종목 상세 일봉 차트 데이터 출처·경계값.

- 외부 pykrx(fetch_ohlcv)는 호출되지 않아야 한다(패치해 호출 시 실패시킨다).
- DB는 Django 테스트 DB. 승인된 수집 실행에 연결된 비조정 저장 일봉만 신뢰한다.
- CSS 픽셀값·SVG 전체 문자열을 그대로 고정하지 않는다(좌표 범위·구조·개수만 확인).
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase

from trading import chart, watchlist
from trading.errors import ApiError
from trading.models import DailyPrice, MarketDataCollectionRun, WatchlistEntry

_UTC = timezone.utc


def _user(email):
    return User.objects.create_user(username=email, email=email, password="x")


def _run(ticker, frm, to, status="success", run_id=None, source="pykrx"):
    run_id = run_id or f"run-{ticker}-{frm}-{to}-{status}"
    MarketDataCollectionRun.objects.create(
        run_id=run_id, data_source=source, ticker=ticker, from_date=frm, to_date=to,
        collected_at=datetime(2024, 1, 1, tzinfo=_UTC), raw_hash="h",
        returned_rows=1, inserted_rows=1, updated_rows=0, excluded_rows=0,
        status=status, failure_reason=None, excluded_reasons={},
    )
    return run_id


def _price(ticker, d, run_id, *, o=1000, h=1100, low=900, c=1050, vol=5000,
           adjusted=False, source="pykrx"):
    DailyPrice.objects.create(
        ticker=ticker, trade_date=d, open_price=o, high_price=h, low_price=low,
        close_price=c, volume=vol, data_source=source, adjusted=adjusted,
        collected_at=datetime(2024, 1, 2, tzinfo=_UTC), collection_run_id=run_id,
    )


class VerifiedRowsTests(TestCase):
    def test_zero_rows(self):
        self.assertEqual(chart.verified_rows("005930"), [])
        self.assertIsNone(chart.build_chart([]))
        self.assertIsNone(chart.latest_change([]))

    def test_one_row_change_not_computable(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 2))
        _price("005930", date(2024, 1, 2), rid)
        rows = chart.verified_rows("005930")
        self.assertEqual(len(rows), 1)
        self.assertFalse(chart.latest_change(rows)["computable"])
        self.assertEqual(len(chart.build_chart(rows)["candles"]), 1)

    def test_many_rows_ascending_and_change(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 5))
        _price("005930", date(2024, 1, 2), rid, c=1000)
        _price("005930", date(2024, 1, 3), rid, c=1100)
        rows = chart.verified_rows("005930")
        self.assertEqual([r["trade_date"] for r in rows],
                         [date(2024, 1, 2), date(2024, 1, 3)])
        summary = chart.latest_change(rows)
        self.assertTrue(summary["computable"])
        self.assertEqual(summary["change"], 100)
        self.assertEqual(summary["state"], "positive")

    def test_excludes_row_without_run(self):
        # collection_run_id가 실행 기록에 없다 → 실제 수집 근거 없음으로 제외.
        _price("005930", date(2024, 1, 2), "seed-no-run")
        self.assertEqual(chart.verified_rows("005930"), [])

    def test_excludes_ticker_mismatch(self):
        rid = _run("000660", date(2024, 1, 2), date(2024, 1, 2))  # 다른 종목 실행
        _price("005930", date(2024, 1, 2), rid)
        self.assertEqual(chart.verified_rows("005930"), [])

    def test_excludes_failed_status(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 2), status="failed")
        _price("005930", date(2024, 1, 2), rid)
        self.assertEqual(chart.verified_rows("005930"), [])

    def test_includes_partial_status(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 2), status="partial")
        _price("005930", date(2024, 1, 2), rid)
        self.assertEqual(len(chart.verified_rows("005930")), 1)

    def test_excludes_out_of_period(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 3))
        _price("005930", date(2024, 1, 10), rid)  # 실행 기간 밖
        self.assertEqual(chart.verified_rows("005930"), [])

    def test_excludes_adjusted_and_other_source(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 4))
        _price("005930", date(2024, 1, 2), rid, adjusted=True)
        _price("005930", date(2024, 1, 3), rid, source="other")
        self.assertEqual(chart.verified_rows("005930"), [])

    def test_flat_prices_no_div_zero(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 3))
        _price("005930", date(2024, 1, 2), rid, o=1000, h=1000, low=1000, c=1000)
        _price("005930", date(2024, 1, 3), rid, o=1000, h=1000, low=1000, c=1000)
        built = chart.build_chart(chart.verified_rows("005930"))
        self.assertEqual(len(built["y_ticks"]), 1)  # 보합: 단일 라벨
        self.assertEqual(chart.latest_change(chart.verified_rows("005930"))["state"], "neutral")

    def test_zero_volume_no_div_zero(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 2))
        _price("005930", date(2024, 1, 2), rid, vol=0)
        built = chart.build_chart(chart.verified_rows("005930"))
        self.assertEqual(built["vmax"], 0)
        self.assertEqual(built["volumes"][0]["h"], 0.0)

    def test_coordinates_within_price_band(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 4))
        _price("005930", date(2024, 1, 2), rid, o=900, h=1200, low=800, c=1100)
        _price("005930", date(2024, 1, 3), rid, o=1100, h=1300, low=1000, c=1050)
        built = chart.build_chart(chart.verified_rows("005930"))
        top, bottom = built["price_top"], built["price_bottom"]
        for cdl in built["candles"]:
            self.assertGreaterEqual(cdl["body_y"], top - 0.01)
            self.assertLessEqual(cdl["body_y"] + cdl["body_h"], bottom + 1.01)
            self.assertGreaterEqual(cdl["high_y"], top - 0.01)
            self.assertLessEqual(cdl["low_y"], bottom + 0.01)

    def test_date_gap_keeps_only_stored_rows(self):
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 31))
        _price("005930", date(2024, 1, 2), rid)
        _price("005930", date(2024, 1, 30), rid)  # 긴 공백
        built = chart.build_chart(chart.verified_rows("005930"))
        self.assertEqual(len(built["candles"]), 2)  # 없는 거래일을 만들지 않는다

    def test_limit_120(self):
        rid = _run("005930", date(2024, 1, 1), date(2024, 12, 31))
        for i in range(125):
            _price("005930", date(2024, 1, 1) + timedelta(days=i), rid)
        rows = chart.verified_rows("005930")
        self.assertEqual(len(rows), 120)
        self.assertEqual(rows[-1]["trade_date"], date(2024, 1, 1) + timedelta(days=124))


class WatchlistServiceTests(TestCase):
    def setUp(self):
        self.a = _user("a@example.com")
        self.b = _user("b@example.com")
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 2))
        _price("005930", date(2024, 1, 2), rid)

    def test_add_rejects_bad_ticker(self):
        for bad in ["12345", "1234567", "abcdef", ""]:
            with self.assertRaises(ApiError) as cm:
                watchlist.add_to_watchlist(self.a, bad)
            self.assertEqual(cm.exception.status_code, 422)

    def test_add_requires_stored_data(self):
        with self.assertRaises(ApiError) as cm:
            watchlist.add_to_watchlist(self.a, "000660")  # 저장 데이터 없음
        self.assertEqual(cm.exception.status_code, 404)

    def test_add_success_and_dedupe(self):
        first = watchlist.add_to_watchlist(self.a, "005930")
        self.assertTrue(first["created"])
        again = watchlist.add_to_watchlist(self.a, "005930")
        self.assertFalse(again["created"])
        self.assertEqual(WatchlistEntry.objects.filter(owner=self.a, ticker="005930").count(), 1)

    def test_limit_30(self):
        for i in range(30):
            WatchlistEntry.objects.create(
                owner=self.a, ticker=f"{100000 + i}", created_at=datetime.now(_UTC)
            )
        with self.assertRaises(ApiError) as cm:
            watchlist.add_to_watchlist(self.a, "005930")
        self.assertEqual(cm.exception.status_code, 409)

    def test_user_isolation(self):
        watchlist.add_to_watchlist(self.a, "005930")
        self.assertEqual(len(watchlist.list_watchlist(self.a)), 1)
        self.assertEqual(watchlist.list_watchlist(self.b), [])

    def test_remove_owner_only(self):
        entry_id = watchlist.add_to_watchlist(self.a, "005930")["entry_id"]
        with self.assertRaises(ApiError) as cm:
            watchlist.remove_from_watchlist(self.b, entry_id)  # 타인 ID
        self.assertEqual(cm.exception.status_code, 404)
        self.assertEqual(WatchlistEntry.objects.filter(id=entry_id).count(), 1)
        watchlist.remove_from_watchlist(self.a, entry_id)
        self.assertEqual(WatchlistEntry.objects.filter(id=entry_id).count(), 0)


class WatchlistViewTests(TestCase):
    def setUp(self):
        self.a = _user("a@example.com")
        self.b = _user("b@example.com")
        rid = _run("005930", date(2024, 1, 2), date(2024, 1, 3))
        _price("005930", date(2024, 1, 2), rid, c=1000)
        _price("005930", date(2024, 1, 3), rid, c=1100)
        # 연결 없는 seed 행(실제처럼 보이지만 실행 기록 없음) → 제외되어야 한다.
        _price("005930", date(2024, 1, 4), "seed-no-run")

    def test_watchlist_requires_login(self):
        res = self.client.get("/watchlist")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login/", res["Location"])

    def test_stock_detail_requires_login(self):
        res = self.client.get("/stocks/005930")
        self.assertEqual(res.status_code, 302)

    def test_add_requires_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.a)
        res = csrf_client.post("/watchlist/add", {"ticker": "005930"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(WatchlistEntry.objects.filter(owner=self.a).count(), 0)

    def test_add_prg_and_isolation(self):
        self.client.force_login(self.a)
        res = self.client.post("/watchlist/add", {"ticker": "005930"})
        self.assertEqual(res.status_code, 303)
        self.assertEqual(res["Location"], "/watchlist")
        self.assertEqual(WatchlistEntry.objects.filter(owner=self.a, ticker="005930").count(), 1)
        # 다른 사용자 목록에는 보이지 않는다.
        self.client.force_login(self.b)
        res_b = self.client.get("/watchlist")
        self.assertEqual(list(res_b.context["entries"]), [])

    def test_remove_other_user_404(self):
        self.client.force_login(self.a)
        entry_id = watchlist.add_to_watchlist(self.a, "005930")["entry_id"]
        self.client.force_login(self.b)
        res = self.client.post(f"/watchlist/{entry_id}/remove")
        self.assertEqual(res.status_code, 404)

    def test_stock_detail_invalid_ticker_404(self):
        self.client.force_login(self.a)
        for bad in ["abc", "12345", "1234567"]:
            self.assertEqual(self.client.get(f"/stocks/{bad}").status_code, 404)

    def test_stock_detail_shows_verified_only(self):
        self.client.force_login(self.a)
        res = self.client.get("/stocks/005930")
        self.assertEqual(res.status_code, 200)
        dates = [r["trade_date"] for r in res.context["rows"]]
        self.assertEqual(dates, [date(2024, 1, 2), date(2024, 1, 3)])
        self.assertNotIn(date(2024, 1, 4), dates)  # 연결 없는 seed 행 제외

    def test_watchlist_wording_uses_stored_trading_day(self):
        # 저장 거래일 간격이 커도 '전일'이 아니라 '직전 저장 거래일'로 표기한다(P1).
        rid = _run("000660", date(2024, 1, 2), date(2024, 1, 31))
        _price("000660", date(2024, 1, 2), rid, c=1000)
        _price("000660", date(2024, 1, 30), rid, c=1100)  # 28일 간격
        self.client.force_login(self.a)
        watchlist.add_to_watchlist(self.a, "000660")
        res = self.client.get("/watchlist")
        self.assertContains(res, "직전 저장 거래일")
        self.assertNotContains(res, "전일")

    def test_stock_detail_wording_uses_stored_trading_day(self):
        rid = _run("000660", date(2024, 1, 2), date(2024, 1, 31))
        _price("000660", date(2024, 1, 2), rid, c=1000)
        _price("000660", date(2024, 1, 30), rid, c=1100)
        self.client.force_login(self.a)
        res = self.client.get("/stocks/000660")
        self.assertContains(res, "직전 저장 거래일")
        self.assertNotContains(res, "전일")

    def test_stylesheet_url_is_cache_busted(self):
        # CSS 변경 시 기존 브라우저가 새 파일을 받도록 정적 URL에 버전을 붙인다(P1).
        self.client.force_login(self.a)
        res = self.client.get("/watchlist")
        self.assertContains(res, "dashboard.css?v=")

    def test_get_no_write_no_external(self):
        self.client.force_login(self.a)
        price_before = DailyPrice.objects.count()
        run_before = MarketDataCollectionRun.objects.count()
        with patch("trading.market_data.fetch_ohlcv", side_effect=AssertionError("외부 호출 금지")):
            self.assertEqual(self.client.get("/watchlist").status_code, 200)
            self.assertEqual(self.client.get("/stocks/005930").status_code, 200)
        self.assertEqual(DailyPrice.objects.count(), price_before)
        self.assertEqual(MarketDataCollectionRun.objects.count(), run_before)
