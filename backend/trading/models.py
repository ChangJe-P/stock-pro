"""기존 PostgreSQL 테이블(T-002~T-004)에 호환 타입으로 매핑한 Django model.

- 모든 KRW 금액은 BigIntegerField, 수집 제외 사유는 JSONField, 수수료율은 기존
  DOUBLE PRECISION과 호환되는 FloatField.
- execution_order_id, collection_run_id는 현재 DB에서 외래키가 아니므로 그대로 정수/문자열로 둔다.
- 스키마는 migration이 관리한다(요청 처리 중 DDL 없음).
"""

from django.conf import settings
from django.db import models


class MarketDataCollectionRun(models.Model):
    run_id = models.CharField(primary_key=True, max_length=64)
    data_source = models.TextField()
    ticker = models.TextField()
    from_date = models.DateField()
    to_date = models.DateField()
    collected_at = models.DateTimeField()
    raw_hash = models.TextField()
    returned_rows = models.IntegerField()
    inserted_rows = models.IntegerField()
    updated_rows = models.IntegerField()
    excluded_rows = models.IntegerField()
    status = models.TextField()
    failure_reason = models.TextField(null=True, blank=True)
    excluded_reasons = models.JSONField(default=dict)

    class Meta:
        db_table = "market_data_collection_runs"


class DailyPrice(models.Model):
    ticker = models.TextField()
    trade_date = models.DateField()
    open_price = models.BigIntegerField()
    high_price = models.BigIntegerField()
    low_price = models.BigIntegerField()
    close_price = models.BigIntegerField()
    volume = models.BigIntegerField()
    data_source = models.TextField()
    adjusted = models.BooleanField()
    collected_at = models.DateTimeField()
    collection_run_id = models.TextField()

    class Meta:
        db_table = "daily_prices"
        constraints = [
            models.UniqueConstraint(fields=["ticker", "trade_date"], name="daily_prices_ticker_trade_date_key"),
        ]


class VirtualAccount(models.Model):
    # T-010: 계좌를 Django 사용자와 1:1로 연결한다. owner 없는 행은 연결 전 legacy 계좌다.
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        db_column="owner_id", related_name="virtual_account",
    )
    created_at = models.DateTimeField()
    policy_version = models.TextField()
    initial_cash_krw = models.BigIntegerField()
    buy_fee_rate = models.FloatField()
    sell_fee_rate = models.FloatField()
    sell_tax_rate = models.FloatField()
    slippage_bps = models.IntegerField()

    class Meta:
        db_table = "virtual_accounts"


class CashLedgerEntry(models.Model):
    account = models.ForeignKey(
        VirtualAccount, on_delete=models.DO_NOTHING, db_column="account_id", related_name="ledger_entries"
    )
    created_at = models.DateTimeField()
    entry_type = models.TextField()
    amount_krw = models.BigIntegerField()
    description = models.TextField()
    # 체결 주문 연결(외래키로 바꾸지 않는다). 주문당 원장 1행을 유일 인덱스로 보장.
    execution_order_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        db_table = "cash_ledger_entries"
        constraints = [
            models.UniqueConstraint(fields=["execution_order_id"], name="uq_cash_ledger_execution_order"),
        ]


class WatchlistEntry(models.Model):
    # T-013: 로그인 사용자별 관심 종목. 종목 코드는 숫자 6자리(서비스에서 검증).
    # 사용자·종목 쌍은 DB 유일 제약으로 중복을 막는다. 가상 계좌·주문·원장과 독립적이다.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="owner_id",
        related_name="watchlist_entries",
    )
    ticker = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        db_table = "watchlist_entries"
        constraints = [
            models.UniqueConstraint(fields=["owner", "ticker"], name="watchlist_entries_owner_ticker_key"),
        ]


class VirtualBuyOrder(models.Model):
    account = models.ForeignKey(
        VirtualAccount, on_delete=models.DO_NOTHING, db_column="account_id", related_name="buy_orders"
    )
    ticker = models.TextField()
    quantity = models.BigIntegerField()
    decision_trade_date = models.DateField()
    created_at = models.DateTimeField()
    status = models.TextField(default="pending")
    executed_at = models.DateTimeField(null=True, blank=True)
    execution_trade_date = models.DateField(null=True, blank=True)
    base_open_price_krw = models.BigIntegerField(null=True, blank=True)
    execution_price_krw = models.BigIntegerField(null=True, blank=True)
    gross_amount_krw = models.BigIntegerField(null=True, blank=True)
    fee_krw = models.BigIntegerField(null=True, blank=True)
    price_data_source = models.TextField(null=True, blank=True)
    price_adjusted = models.BooleanField(null=True, blank=True)
    price_collection_run_id = models.TextField(null=True, blank=True)
    termination_reason = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "virtual_buy_orders"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="virtual_buy_orders_quantity_positive"),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "filled", "rejected_insufficient_cash"]),
                name="virtual_buy_orders_status_valid",
            ),
        ]
