# User Virtual Trading UI Flow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give each authenticated Jumong user real Django Template screens for virtual buy entry, own order history/manual virtual execution, and own account details.

**Architecture:** Keep the existing Django single service. Add protected HTML views and forms that call the already-tested `trading.orders`, `trading.accounts`, and `trading.ownership` services with `request.user`; do not alter JSON APIs, order algorithms, or models. Use a shared Django base template and the existing static stylesheet for five real navigation destinations.

**Tech Stack:** Python 3.12, Django 5.2, Django Template, Django ORM, PostgreSQL, Docker Compose, existing static CSS.

**Spec:** `docs/superpowers/specs/2026-11-13-user-virtual-trading-ui-flow-design.md`

## Global Constraints

- Work only on `codex/ui-flow`; do not push, create a PR, or merge.
- Use only virtual cash, virtual accounts, virtual buy orders, and stored daily prices. Never add an actual financial account, actual money, payment, actual order, or automatic trading path.
- Reuse `orders.create_order(user, ticker, quantity, decision_trade_date)` and `orders.execute_order(user, order_id)` unchanged. A fill must remain the first stored trading-day open strictly after the decision date.
- Use Django Template, semantic HTML, and existing static CSS only. Do not add JavaScript, frontend frameworks, CSS/icon libraries, CDN resources, fonts, images, dependencies, migrations, or configuration values.
- Every new HTML POST is CSRF-protected and every user-scoped service call receives `request.user`. GET must be read-only.
- Do not read, print, change, or commit `.env`, OAuth values, KRX credentials, tokens, or complete connection strings.

## Review Focus

- A trade form submission must create only the logged-in user's pending order; add an A/B ownership test in Task 2.
- A trade or order-history GET must not write an order, ledger entry, account, collection run, or start an external fetch; add read-only tests in Task 2.
- A pending order must be the only state with an HTML execution button, and a manual execution must still use the next stored day open with no external request; test this in Task 3.
- Invalid form data and service errors must be visible next to the form without losing the typed values or exposing configuration values; test this in Task 2.
- Small-screen tables must retain labels and all five navigation destinations must resolve for an authenticated user; test render contracts and manually inspect responsive layouts in Task 4.

---

### Task 1: Define protected HTML routes and shared navigation

**Files:**
- Create: `backend/templates/trading/base.html`
- Modify: `backend/jumong/urls.py`
- Modify: `backend/trading/views.py`
- Modify: `backend/templates/trading/dashboard.html`
- Modify: `backend/templates/trading/setup.html`
- Modify: `backend/trading/static/trading/dashboard.css`
- Test: `backend/trading/tests.py`

**Interfaces:**
- Consumes: authenticated `request.user`, current `dashboard` and `setup` contexts.
- Produces: named URLs `trade`, `orders_history`, and `account_view`; shared `active_nav` context used by all five pages.

- [ ] **Step 1: Write failing authenticated render tests for the five navigation destinations**

Add tests asserting `/`, `/trade`, `/orders`, `/setup`, and `/account` return 200 for a logged-in user, expose five real navigation hrefs, and mark only the current page with `aria-current="page"`. Assert a logged-out request to each new HTML address redirects to `/login/`.

- [ ] **Step 2: Run the focused render tests before implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new navigation test class>`

Expected: FAIL because `/trade`, `/orders`, and `/account` do not exist yet.

- [ ] **Step 3: Add named protected HTML routes and a shared base template**

Create `base.html` with the virtual-learning disclaimer, text navigation for dashboard/trade/orders/setup/account, authenticated email, and existing CSRF logout form. Add `trade`, `orders_history`, and `account_view` routes; make dashboard and setup extend the base instead of duplicating header markup. Each view passes `active_nav` and only real, user-scoped context.

- [ ] **Step 4: Extend CSS for the common application shell without changing the established visual tokens**

Make the active navigation state, compact header, forms, notices, table cards, and 44px controls readable at 375px, 768px, 1024px, and 1440px. Keep text navigation; do not add decorative icons, external assets, or a dark theme.

- [ ] **Step 5: Run the focused render tests after implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new navigation test class>`

Expected: PASS.

- [ ] **Step 6: Commit the common HTML shell**

```bash
git add backend/jumong/urls.py backend/trading/views.py backend/templates/trading/base.html backend/templates/trading/dashboard.html backend/templates/trading/setup.html backend/trading/static/trading/dashboard.css backend/trading/tests.py
git commit -m "feat: add virtual trading app navigation"
```

### Task 2: Add the virtual buy order entry page

**Files:**
- Create: `backend/trading/forms.py`
- Create: `backend/templates/trading/trade.html`
- Modify: `backend/trading/views.py`
- Modify: `backend/trading/tests.py`

**Interfaces:**
- Consumes: `orders.create_order(user, ticker, quantity, decision_trade_date)`, `ownership.get_account_for_user(user)`, and stored daily-price validation already in the service.
- Produces: `VirtualBuyOrderForm`; `trade` GET/POST with a 303 redirect to `orders_history?created=<order_id>` on success.

- [ ] **Step 1: Write failing form-flow tests**

Test that the authenticated `/trade` GET is read-only; an account-less user sees the setup guidance and no submit control; valid POST with seeded decision-day daily price creates one pending order for that user and returns 303 to the orders page; malformed ticker/quantity/date and absent stored decision-day price show a safe form error without creating an order or requesting external data.

- [ ] **Step 2: Run the form-flow tests before implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new trade form test class>`

Expected: FAIL because the form and POST behavior do not exist.

- [ ] **Step 3: Implement `VirtualBuyOrderForm` and the protected `trade(request)` view**

Use visible fields: six-digit `ticker`, positive integer `quantity`, and `decision_trade_date` with `type="date"`. On valid POST call the existing service with `request.user`, preserve `ApiError` detail only as a non-field form error, and 303 redirect after success. Do not duplicate order validation, reserve cash, execute an order, or call market-data collection.

- [ ] **Step 4: Implement the trade template**

Explain in plain Korean that the form creates a virtual pending order, no cash is deducted at submission, and only the first stored next trading-day open can later be used for a manual virtual fill. Use `fieldset`, `label`, helper text, inline errors, and a single primary submit action.

- [ ] **Step 5: Run the form-flow tests after implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new trade form test class>`

Expected: PASS.

- [ ] **Step 6: Commit the virtual trade entry flow**

```bash
git add backend/trading/forms.py backend/trading/views.py backend/templates/trading/trade.html backend/trading/tests.py
git commit -m "feat: add virtual buy order form"
```

### Task 3: Add own order history and explicit virtual execution

**Files:**
- Create: `backend/templates/trading/orders.html`
- Modify: `backend/jumong/urls.py`
- Modify: `backend/trading/views.py`
- Modify: `backend/trading/tests.py`

**Interfaces:**
- Consumes: `orders.list_orders(user)` and `orders.execute_order(user, order_id)`.
- Produces: read-only `orders_history(request)` and CSRF-protected `trade_order_execute(request, order_id)`; a 303 redirect to `orders_history?executed=<order_id>` after a successful service call.

- [ ] **Step 1: Write failing history and execution tests**

Seed two users and stored prices. Assert history shows only the logged-in user's order; only `pending` orders show the virtual execution form; a POST execution of the user's pending order uses the stored next-day open and returns 303; no external fetch occurs; another user's order ID returns 404; a missing next-day price keeps pending and renders the safe error state.

- [ ] **Step 2: Run the history tests before implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new order history test class>`

Expected: FAIL because no HTML history or execution route exists.

- [ ] **Step 3: Implement user-scoped history and execution views**

Build the history context only from the current user's account/orders. Translate the three existing statuses into the specified Korean explanation alongside the raw saved facts. `trade_order_execute` calls the existing service exactly once with `request.user`; it must not change the service algorithm or invoke market-data collection. On `ApiError`, re-render the user's history with a safe error and the service status code.

- [ ] **Step 4: Implement the orders template**

Show a labelled table/card layout with order status, decision date, execution facts, and accounting facts. Render the explicit virtual-execution form only for `pending`; label it as a manual learning action and state that it is not a real order or automatic execution.

- [ ] **Step 5: Run the history tests after implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new order history test class>`

Expected: PASS.

- [ ] **Step 6: Commit the order history flow**

```bash
git add backend/jumong/urls.py backend/trading/views.py backend/templates/trading/orders.html backend/trading/tests.py
git commit -m "feat: add virtual order history"
```

### Task 4: Add the own-account screen and complete regression checks

**Files:**
- Create: `backend/templates/trading/account.html`
- Modify: `backend/trading/views.py`
- Modify: `backend/trading/tests.py`
- Modify: `backend/trading/static/trading/dashboard.css`
- Create: `docs/handoffs/T-011-claude-handoff.md`

**Interfaces:**
- Consumes: `ownership.get_account_for_user(user)`, `accounts.available_cash(account)`, and the current user's `account.ledger_entries` relation.
- Produces: read-only `account_view(request)` with at most 20 recent own ledger rows.

- [ ] **Step 1: Write failing account-screen tests**

Assert `/account` has no writes on GET, shows only the logged-in user's account and ledger entries, gives account-start guidance when none exists, does not include any reset/edit action, and keeps the shared navigation/logout form.

- [ ] **Step 2: Run the account tests before implementation**

Run: `docker compose exec web python manage.py test trading.tests.<new account screen test class>`

Expected: FAIL because the account route and template do not exist.

- [ ] **Step 3: Implement `account_view(request)` and its template**

Fetch only the authenticated user’s account. Display the login email, policy snapshot facts already stored on that account, current virtual cash, and up to 20 recent ledger rows. Do not create, reset, alter, or expose accounts/entries that belong to another user.

- [ ] **Step 4: Run complete automated verification**

Run:

```bash
docker compose up -d --build web
docker compose exec web python manage.py test trading
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
git diff --check origin/dev...HEAD
```

Expected: all Django tests pass, check reports no issues, migration dry-run reports no changes, and diff check reports no whitespace error.

- [ ] **Step 5: Complete browser verification and handoff**

With an authenticated local user, inspect `/`, `/trade`, `/orders`, `/setup`, and `/account` at 1440px, 1024px, 768px, and 375px. Use existing test data only; do not perform real pykrx collection merely for UI verification. Record what was automated versus manually viewed in the handoff, then commit it.

```bash
git add backend/trading/views.py backend/templates/trading/account.html backend/trading/static/trading/dashboard.css backend/trading/tests.py docs/handoffs/T-011-claude-handoff.md
git commit -m "docs: hand off virtual trading UI flow"
```

## Self-Review

- **Spec coverage:** Tasks 1–4 cover five-page navigation, virtual buy entry, user-scoped history/manual fill, account/ledger display, responsive CSS, access control, and required verification.
- **Step scan:** Each implementation step names the exact view, service boundary, or template behavior; no step asks for an unspecified feature.
- **Type consistency:** `VirtualBuyOrderForm` converts form data to the existing order service input types; views always pass `request.user`; the existing service still owns fill calculations and state transitions.
- **Review Focus:** Task 2 covers form ownership/read-only/error behavior; Task 3 covers pending-only execution, next-day-open, ownership, and no-fetch behavior; Task 4 covers account isolation and responsive/manual checks.
- **Proportion:** This plan adds only the HTML workflow missing after T-010. It intentionally defers charts, watchlists, sell, loss limits, and Notion export.
