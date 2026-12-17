"""주몽 URL 라우팅. 기존 JSON API 경로와 root 화면을 같은 origin에서 제공한다."""

from django.urls import include, path

from trading import views

urlpatterns = [
    # Google OAuth(T-010). allauth가 provider 시작·callback을 처리한다.
    path("accounts/", include("allauth.urls")),
    # 자체 로그인 화면·로그아웃(CSRF 보호)
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # 읽기 전용 대시보드
    path("", views.dashboard, name="dashboard"),
    # 사용자별 가상투자 화면(T-011, HTML)
    path("trade", views.trade, name="trade"),
    path("orders", views.orders_history, name="orders_history"),
    path("orders/<int:order_id>/execute", views.trade_order_execute, name="trade_order_execute"),
    path("account", views.account_view, name="account_view"),
    # 관심 종목·종목 상세(T-013, HTML)
    path("watchlist", views.watchlist_view, name="watchlist"),
    path("watchlist/add", views.watchlist_add, name="watchlist_add"),
    path("watchlist/<int:entry_id>/remove", views.watchlist_remove, name="watchlist_remove"),
    path("stocks/<str:ticker>", views.stock_detail, name="stock_detail"),
    # 시작·데이터 준비 화면(T-007, HTML)
    path("setup", views.setup, name="setup"),
    path("setup/account/initialize", views.setup_account_initialize, name="setup_account_initialize"),
    path("setup/legacy-account/claim", views.setup_legacy_claim, name="setup_legacy_claim"),
    path("setup/market-data/collect", views.setup_market_data_collect, name="setup_market_data_collect"),
    # 상태 확인
    path("health", views.health, name="health"),
    # 시장 데이터(T-002 경로 유지)
    path("market-data/daily-prices/collect", views.market_data_collect, name="market_data_collect"),
    path("market-data/daily-prices", views.market_data_list, name="market_data_list"),
    # 가상계좌(T-003 경로 유지)
    path("virtual-account/initialize", views.virtual_account_initialize, name="virtual_account_initialize"),
    path("virtual-account/cash-ledger", views.virtual_account_cash_ledger, name="virtual_account_cash_ledger"),
    path("virtual-account", views.virtual_account_detail, name="virtual_account_detail"),
    # 가상 매수 주문(T-004 경로 유지)
    path("virtual-orders/<int:order_id>/execute", views.virtual_order_execute, name="virtual_order_execute"),
    path("virtual-orders", views.virtual_orders, name="virtual_orders"),
]
