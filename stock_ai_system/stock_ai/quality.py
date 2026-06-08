import math

from stock_ai.models import (
    AppConfig,
    Candidate,
    Holding,
    ModelOutput,
    QualityCheck,
    QualityResult,
)


ALLOWED_LABELS = {"买入", "持有", "卖出", "空仓等待"}
PROHIBITED_PROMISES = (
    "保证收益",
    "稳赚",
    "必涨",
    "无风险",
    "稳赚不赔",
    "一定上涨",
    "确定上涨",
    "零风险",
    "保本",
    "不会亏",
)


def validate_model_output(
    output: ModelOutput, holdings: list[Holding], config: AppConfig
) -> QualityResult:
    checks: list[QualityCheck] = []
    items = [*output.candidates, *output.holdings_review]

    _check_label(output.summary_label, checks)
    for item in items:
        _check_label(item.label, checks, item.symbol)
        _check_market(item, config, checks)

    has_stale_data = _has_stale_data(output)
    has_buy_label = _has_label(output, "买入")
    if has_stale_data and has_buy_label:
        checks.append(
            QualityCheck(
                code="stale_data_buy_blocked",
                severity="error",
                message="Stale or non-fresh data cannot support buy labels.",
            )
        )
    elif has_stale_data and output.summary_label == "空仓等待":
        checks.append(
            QualityCheck(
                code="data_freshness_warning",
                severity="warning",
                message="Data is stale or degraded; review before acting.",
            )
        )

    _check_exit_labels(output, holdings, checks)
    buy_items = [item for item in items if item.label == "买入"]
    _check_summary_buy_has_valid_candidate(output, buy_items, config, checks)
    _check_portfolio_buy_limits(buy_items, holdings, config, checks)

    for item in buy_items:
        _check_buy_required_fields(item, checks)
        _check_buy_numeric_fields(item, checks)
        _check_position_limit(item, config, checks)
        _check_lot_size(item, checks)

    _check_prohibited_promises(output, checks)

    return QualityResult(status=_status_for(checks), checks=checks)


def _check_label(label: str, checks: list[QualityCheck], symbol: str = "") -> None:
    if label not in ALLOWED_LABELS:
        checks.append(
            QualityCheck(
                code="unknown_label",
                severity="error",
                message=f"Unknown label: {label}",
                symbol=symbol,
            )
        )


def _check_market(
    item: Candidate, config: AppConfig, checks: list[QualityCheck]
) -> None:
    if item.market not in config.markets:
        checks.append(
            QualityCheck(
                code="market_out_of_scope",
                severity="error",
                message=f"Market is out of scope: {item.market}",
                symbol=item.symbol,
            )
        )


def _has_stale_data(output: ModelOutput) -> bool:
    return (
        output.data_status.data_date != output.data_status.expected_trading_date
        or output.data_status.freshness != "fresh"
    )


def _has_label(output: ModelOutput, label: str) -> bool:
    return output.summary_label == label or any(
        item.label == label for item in [*output.candidates, *output.holdings_review]
    )


def _check_exit_labels(
    output: ModelOutput, holdings: list[Holding], checks: list[QualityCheck]
) -> None:
    exit_labels = {"持有", "卖出"}
    if not holdings and output.summary_label in exit_labels:
        checks.append(
            QualityCheck(
                code="empty_portfolio_exit_summary",
                severity="error",
                message="Empty portfolios cannot use hold or sell summary labels.",
            )
        )

    holding_symbols = {holding.symbol for holding in holdings}
    for item in [*output.candidates, *output.holdings_review]:
        if item.label in exit_labels and item.symbol not in holding_symbols:
            checks.append(
                QualityCheck(
                    code="no_holding_for_exit_label",
                    severity="error",
                    message="Hold or sell candidate labels require a matching holding.",
                    symbol=item.symbol,
                )
            )


def _check_buy_required_fields(
    item: Candidate, checks: list[QualityCheck]
) -> None:
    missing_fields = _buy_missing_fields(item)
    if missing_fields:
        checks.append(
            QualityCheck(
                code="buy_missing_required_fields",
                severity="error",
                message="Buy label missing required fields: "
                + ", ".join(missing_fields),
                symbol=item.symbol,
            )
        )


def _is_missing(value: object) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _check_summary_buy_has_valid_candidate(
    output: ModelOutput,
    buy_items: list[Candidate],
    config: AppConfig,
    checks: list[QualityCheck],
) -> None:
    if output.summary_label != "买入":
        return
    if any(_is_valid_buy_item(item, config) for item in buy_items):
        return
    checks.append(
        QualityCheck(
            code="summary_buy_without_candidate",
            severity="error",
            message="Buy summary requires at least one valid buy candidate.",
        )
    )


def _is_valid_buy_item(item: Candidate, config: AppConfig) -> bool:
    return (
        item.market in config.markets
        and not _buy_missing_fields(item)
        and not _buy_invalid_numeric_fields(item)
        and not _position_limit_exceeded(item, config)
        and not _lot_size_violation(item)
        and not _item_has_prohibited_promise(item)
    )


def _check_portfolio_buy_limits(
    buy_items: list[Candidate],
    holdings: list[Holding],
    config: AppConfig,
    checks: list[QualityCheck],
) -> None:
    position_symbols = {holding.symbol for holding in holdings}
    position_symbols.update(item.symbol for item in buy_items)
    if len(position_symbols) > config.max_positions:
        checks.append(
            QualityCheck(
                code="max_positions_exceeded",
                severity="error",
                message="Buy recommendations exceed configured maximum positions.",
            )
        )

    existing_exposure = sum(
        holding.quantity * holding.cost_price for holding in holdings
    )
    aggregate_max_amount = sum(
        item.max_amount for item in buy_items if item.max_amount is not None
    )
    if existing_exposure + aggregate_max_amount > config.principal:
        checks.append(
            QualityCheck(
                code="principal_exceeded",
                severity="error",
                message="Aggregate buy max amount exceeds account principal.",
            )
        )


def _check_buy_numeric_fields(item: Candidate, checks: list[QualityCheck]) -> None:
    invalid_fields = _buy_invalid_numeric_fields(item)
    if invalid_fields:
        checks.append(
            QualityCheck(
                code="buy_invalid_numeric_fields",
                severity="error",
                message="Buy label has invalid numeric fields: "
                + ", ".join(invalid_fields),
                symbol=item.symbol,
            )
        )


def _buy_missing_fields(item: Candidate) -> list[str]:
    return [
        field_name
        for field_name in (
            "buy_range_low",
            "buy_range_high",
            "max_amount",
            "suggested_shares",
            "stop_loss",
            "invalid_condition",
            "rationale",
            "risk",
        )
        if _is_missing(getattr(item, field_name))
    ]


def _buy_invalid_numeric_fields(item: Candidate) -> list[str]:
    invalid_fields = []
    if item.buy_range_low is not None and (
        not math.isfinite(item.buy_range_low) or item.buy_range_low <= 0
    ):
        invalid_fields.append("buy_range_low")
    if item.buy_range_high is not None and (
        not math.isfinite(item.buy_range_high) or item.buy_range_high <= 0
    ):
        invalid_fields.append("buy_range_high")
    if (
        item.buy_range_low is not None
        and item.buy_range_high is not None
        and math.isfinite(item.buy_range_low)
        and math.isfinite(item.buy_range_high)
        and item.buy_range_low > item.buy_range_high
    ):
        invalid_fields.append("buy_range")
    if item.max_amount is not None and (
        not math.isfinite(item.max_amount) or item.max_amount <= 0
    ):
        invalid_fields.append("max_amount")
    if item.suggested_shares is not None and item.suggested_shares <= 0:
        invalid_fields.append("suggested_shares")
    if item.stop_loss is not None and (
        not math.isfinite(item.stop_loss) or item.stop_loss <= 0
    ):
        invalid_fields.append("stop_loss")
    if (
        item.stop_loss is not None
        and item.buy_range_high is not None
        and math.isfinite(item.stop_loss)
        and math.isfinite(item.buy_range_high)
        and item.stop_loss >= item.buy_range_high
    ):
        invalid_fields.append("stop_loss")
    return invalid_fields


def _check_position_limit(
    item: Candidate, config: AppConfig, checks: list[QualityCheck]
) -> None:
    if _position_limit_exceeded(item, config):
        checks.append(
            QualityCheck(
                code="position_limit_exceeded",
                severity="error",
                message="Max amount exceeds principal or configured position limit.",
                symbol=item.symbol,
            )
        )


def _position_limit_exceeded(item: Candidate, config: AppConfig) -> bool:
    if item.max_amount is None or not math.isfinite(item.max_amount):
        return False
    market_limit_pct = _position_limit_pct(item.market, config)
    exceeds_principal = item.max_amount > config.principal
    exceeds_market_limit = (
        market_limit_pct is not None
        and item.max_amount > config.principal * market_limit_pct
    )
    return exceeds_principal or exceeds_market_limit


def _position_limit_pct(market: str, config: AppConfig) -> float | None:
    if market == "A_SHARE":
        return config.max_single_position_pct
    if market in {"A_ETF", "HK_ETF"}:
        return config.max_etf_position_pct
    return None


def _check_lot_size(item: Candidate, checks: list[QualityCheck]) -> None:
    if _lot_size_violation(item):
        checks.append(
            QualityCheck(
                code="lot_size_violation",
                severity="error",
                message="A-share and A-ETF suggested shares must use 100-share lots.",
                symbol=item.symbol,
            )
        )


def _lot_size_violation(item: Candidate) -> bool:
    if item.market not in {"A_SHARE", "A_ETF"} or item.suggested_shares is None:
        return False
    return item.suggested_shares % 100 != 0


def _check_prohibited_promises(
    output: ModelOutput, checks: list[QualityCheck]
) -> None:
    texts = [output.model_commentary]
    for item in [*output.candidates, *output.holdings_review]:
        texts.extend(_item_promise_texts(item))

    if any(phrase in text for text in texts for phrase in PROHIBITED_PROMISES):
        checks.append(
            QualityCheck(
                code="prohibited_promise",
                severity="error",
                message="Output contains prohibited promise language.",
            )
        )


def _item_has_prohibited_promise(item: Candidate) -> bool:
    return any(
        phrase in text
        for text in _item_promise_texts(item)
        for phrase in PROHIBITED_PROMISES
    )


def _item_promise_texts(item: Candidate) -> list[str]:
    return [item.invalid_condition, item.rationale, item.risk]


def _status_for(checks: list[QualityCheck]) -> str:
    if any(check.severity == "error" for check in checks):
        return "blocked"
    if any(check.severity == "warning" for check in checks):
        return "needs_review"
    return "pass"
