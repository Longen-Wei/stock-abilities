# Pre-Close Data Mode Design

## Problem

The daily stock AI runner currently treats an open trading day as the expected data date regardless of the current time. When the user runs the system before the A-share close, such as 2026-06-09 00:44 CST, the latest complete daily bar is still the previous open trading day. The system then marks otherwise valid previous-day data as delayed and blocks all actionable pre-market planning.

## Goal

Add a pre-close data mode so runs before the A-share post-close cutoff use the previous completed trading day as the expected data date. Runs after the cutoff keep using the current open trading day.

## Scope

- A-share daily-data timing only.
- No automatic trading.
- No relaxation of quality gates when data is genuinely stale.
- No changes to position sizing, labels, or prohibited-promises checks.

## Behavior

The market calendar resolver accepts an optional `as_of` datetime and a cutoff time. The default cutoff is 15:35 local time, matching the scheduler.

- Before 15:35 on an open trading day, expected data date is the previous open trading day.
- At or after 15:35 on an open trading day, expected data date is that trading day.
- On weekends or non-open days, expected data date is the latest open trading day before that date.
- If Tushare trade calendar is unavailable, the resolver falls back to a weekday heuristic with the same pre-close behavior.

## Reporting

The prompt receives the resolved expected data date. If the model uses data from that date and marks freshness as `fresh`, quality checks should pass unless another risk gate fails.

## Tests

Add unit tests for:

- Tushare calendar returns previous open date before cutoff.
- Tushare calendar returns current open date after cutoff.
- Fallback weekday logic returns previous weekday before cutoff.
- CLI fixture run on 2026-06-09 before cutoff with 2026-06-08 data passes quality.
