from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class TradingDateResult:
    expected_date: date
    source: str
    note: str = ""


def _resolve_weekday(today: date) -> date:
    """Return the nearest trading day (Mon-Fri) on or before today."""
    wd = today.weekday()  # 0=Mon .. 6=Sun
    if wd < 5:
        return today
    # Saturday → Friday; Sunday → Friday
    offset = wd - 4
    return today - timedelta(days=offset)


def resolve_expected_trading_date(
    today: date,
    token: str | None,
    pro_client=None,
) -> TradingDateResult:
    """Determine the expected trading date.

    When a Tushare token is available, query the trade_cal API first;
    fall back to a simple weekday heuristic on any error.  When no token
    is available, use the weekday heuristic directly.
    """
    if not token:
        return TradingDateResult(
            expected_date=_resolve_weekday(today),
            source="weekday_fallback",
            note="Tushare token unavailable",
        )

    if pro_client is None:
        import tushare as ts

        ts.set_token(token)
        pro_client = ts.pro_api()

    try:
        result = pro_client.trade_cal(
            exchange="SSE",
            start_date=(today - timedelta(days=15)).strftime("%Y%m%d"),
            end_date=today.strftime("%Y%m%d"),
            is_open="1",
        )
        open_dates = _open_dates_from_trade_cal(result)
        if today in open_dates:
            return TradingDateResult(
                expected_date=today,
                source="tushare_trade_cal",
            )
        # If today is not in the open-dates list, fall through to weekday.
    except Exception:
        pass

    return TradingDateResult(
        expected_date=_resolve_weekday(today),
        source="weekday_fallback",
        note="Tushare trade calendar unavailable",
    )


def _open_dates_from_trade_cal(result) -> set[date]:
    records = _trade_cal_records(result)
    open_dates: set[date] = set()
    for item in records:
        if isinstance(item, dict):
            raw_date = str(item.get("cal_date", ""))
        else:
            raw_date = str(item)
        if not raw_date:
            continue
        try:
            open_dates.add(date(int(raw_date[:4]), int(raw_date[4:6]), int(raw_date[6:8])))
        except (ValueError, IndexError):
            pass
    return open_dates


def _trade_cal_records(result) -> list:
    if hasattr(result, "to_dict"):
        return result.to_dict("records")
    if isinstance(result, list):
        return result
    if hasattr(result, "cal_date"):
        raw = result.cal_date
        if isinstance(raw, list):
            return raw
        try:
            return list(raw)
        except TypeError:
            return []
    return []
