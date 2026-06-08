from datetime import date

from stock_ai.market_calendar import TradingDateResult, resolve_expected_trading_date


class FakeProClient:
    """Fake Tushare pro_client that returns canned trade_cal data."""

    def trade_cal(self, exchange, start_date, end_date, is_open):
        assert exchange == "SSE"
        assert is_open == "1"
        return [
            {"cal_date": "20260604"},
            {"cal_date": "20260605"},
            {"cal_date": "20260608"},
        ]


def test_no_token_weekday_returns_today_with_fallback_source():
    """周一无 token 时返回当天，source=weekday_fallback。"""
    result = resolve_expected_trading_date(today=date(2026, 6, 8), token=None)

    assert isinstance(result, TradingDateResult)
    assert result.expected_date == date(2026, 6, 8)
    assert result.source == "weekday_fallback"
    assert result.note == "Tushare token unavailable"


def test_no_token_weekend_returns_previous_friday():
    """周日无 token 时返回前一个周五。"""
    result = resolve_expected_trading_date(today=date(2026, 6, 7), token=None)

    assert result.expected_date == date(2026, 6, 5)
    assert result.source == "weekday_fallback"
    assert result.note == "Tushare token unavailable"


def test_with_token_and_trade_cal_returns_today_when_open():
    """有 token 且 Tushare 返回的交易日包含当天时，返回当天。"""
    fake = FakeProClient()
    result = resolve_expected_trading_date(
        today=date(2026, 6, 8),
        token="from-env",
        pro_client=fake,
    )

    assert result.expected_date == date(2026, 6, 8)
    assert result.source == "tushare_trade_cal"
    assert result.note == ""
