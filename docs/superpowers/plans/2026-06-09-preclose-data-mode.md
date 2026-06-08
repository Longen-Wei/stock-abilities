# Pre-Close Data Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make pre-close daily runs use the previous completed trading day as the expected market-data date.

**Architecture:** Keep the behavior in `stock_ai.market_calendar`, because it already owns expected trading-date resolution. The CLI passes an optional `as_of` datetime derived from either current local time or a test-only argument, and quality validation remains unchanged.

**Tech Stack:** Python standard library `datetime`, existing Tushare trade calendar hook, pytest.

---

### Task 1: Market Calendar Pre-Close Resolution

**Files:**
- Modify: `stock_ai_system/stock_ai/market_calendar.py`
- Test: `stock_ai_system/tests/test_market_calendar.py`

- [ ] **Step 1: Write failing tests**

Add tests that call:

```python
from datetime import date, datetime, time

result = resolve_expected_trading_date(
    today=date(2026, 6, 9),
    token="from-env",
    pro_client=FakeProClient(),
    as_of=datetime(2026, 6, 9, 9, 0),
)
assert result.expected_date == date(2026, 6, 8)
assert result.source == "tushare_trade_cal_pre_close"

result = resolve_expected_trading_date(
    today=date(2026, 6, 9),
    token="from-env",
    pro_client=FakeProClient(),
    as_of=datetime(2026, 6, 9, 15, 36),
)
assert result.expected_date == date(2026, 6, 9)
assert result.source == "tushare_trade_cal"
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_market_calendar.py -q
```

Expected: fails because `resolve_expected_trading_date` does not accept `as_of`.

- [ ] **Step 3: Implement minimal resolver behavior**

Add `as_of: datetime | None = None` and `post_close_cutoff: time = time(15, 35)`. When today is open and `as_of.time() < post_close_cutoff`, return the latest open date before today.

- [ ] **Step 4: Run tests to verify pass**

Run the same market-calendar test command. Expected: all tests pass.

### Task 2: CLI Pre-Close Fixture Behavior

**Files:**
- Modify: `stock_ai_system/stock_ai/cli.py`
- Test: `stock_ai_system/tests/test_cli.py`

- [ ] **Step 1: Write failing CLI test**

Add a fixture run using `--today 2026-06-09 --as-of 2026-06-09T09:00:00` with the existing fixture whose data date is 2026-06-08. Assert `quality:  pass` and summary contains expected trading date `2026-06-08`.

- [ ] **Step 2: Run test to verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_cli.py::test_pre_close_fixture_uses_previous_complete_trading_day -q
```

Expected: fails because CLI does not accept `--as-of`.

- [ ] **Step 3: Implement CLI argument**

Add `--as-of` to `run`, parse it with `datetime.fromisoformat`, and pass it to `resolve_expected_trading_date`.

- [ ] **Step 4: Verify CLI test and full suite**

Run the targeted CLI test, then:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests -q
```

Expected: all tests pass.

### Task 3: Regenerate Today Report

**Files:**
- Runtime output: `stock_ai_system/reports/2026-06-09/summary.md`
- Runtime output: `outputs/stock_ai_summary_2026-06-09.md`
- Runtime output: `outputs/stock_ai_report_2026-06-09.xlsx`

- [ ] **Step 1: Run pre-close mode with today's date**

Run:

```bash
export TUSHARE_TOKEN="$(cat "$HOME/.tushare/token")"
stock_ai_system/scripts/run_daily.sh --today 2026-06-09 --as-of 2026-06-09T00:44:56
```

Expected: prompt resolves expected trading date to 2026-06-08.

- [ ] **Step 2: Review generated quality status**

Expected: if model marks 2026-06-08 data as fresh, quality may be `pass`; if model chooses wait-only with warnings, report the exact quality result.

- [ ] **Step 3: Copy user-facing reports**

Copy generated summary and Excel report into `outputs/` for user access.

### Task 4: Commit And Publish

**Files:**
- Commit tracked code, tests, spec, and plan only.
- Do not commit `outputs/`, reports, `.DS_Store`, or raw token material.

- [ ] **Step 1: Secret scan**

Run:

```bash
rg -n "TUSHARE_TOKEN|tushare_token|api_key|secret|[0-9a-f]{64}" docs stock_ai_system
```

Expected: no raw token value; documentation references to environment variable names are allowed.

- [ ] **Step 2: Commit**

Run:

```bash
git add docs/superpowers/specs/2026-06-09-preclose-data-mode-design.md docs/superpowers/plans/2026-06-09-preclose-data-mode.md stock_ai_system/stock_ai/market_calendar.py stock_ai_system/stock_ai/cli.py stock_ai_system/tests/test_market_calendar.py stock_ai_system/tests/test_cli.py
git commit -m "fix: support pre-close data date resolution"
```

- [ ] **Step 3: Push and open PR**

Push `preclose-data-mode` and create a PR against `main`, or merge locally if the user asks for direct integration.
