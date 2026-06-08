from stock_ai.models import (
    AppConfig,
    Candidate,
    Holding,
    ModelOutput,
    QualityCheck,
    QualityResult,
)


ALLOWED_LABELS = {"买入", "持有", "卖出", "空仓等待"}
PROHIBITED_PROMISES = ("保证收益", "稳赚", "必涨", "无风险", "稳赚不赔")


def validate_model_output(
    output: ModelOutput, holdings: list[Holding], config: AppConfig
) -> QualityResult:
    checks: list[QualityCheck] = []
    items = [*output.candidates, *output.holdings_review]

    _check_label(output.summary_label, checks)
    for item in items:
        _check_label(item.label, checks, item.symbol)
        _check_market(item, config, checks)

    if _has_stale_data(output) and _has_label(output, "买入"):
        checks.append(
            QualityCheck(
                code="stale_data_buy_blocked",
                severity="error",
                message="Stale or non-fresh data cannot support buy labels.",
            )
        )

    if not holdings and _has_any_label(output, {"持有", "卖出"}):
        checks.append(
            QualityCheck(
                code="empty_holdings_action_blocked",
                severity="error",
                message="Hold or sell labels require existing holdings.",
            )
        )

    for item in items:
        if item.label != "买入":
            continue
        _check_buy_required_fields(item, checks)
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


def _has_any_label(output: ModelOutput, labels: set[str]) -> bool:
    return output.summary_label in labels or any(
        item.label in labels for item in [*output.candidates, *output.holdings_review]
    )


def _check_buy_required_fields(
    item: Candidate, checks: list[QualityCheck]
) -> None:
    missing_fields = [
        field_name
        for field_name in (
            "buy_range_low",
            "buy_range_high",
            "max_amount",
            "suggested_shares",
            "stop_loss",
            "invalid_condition",
        )
        if _is_missing(getattr(item, field_name))
    ]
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
    return value is None or value == ""


def _check_position_limit(
    item: Candidate, config: AppConfig, checks: list[QualityCheck]
) -> None:
    if item.max_amount is None:
        return
    market_limit_pct = _position_limit_pct(item.market, config)
    exceeds_principal = item.max_amount > config.principal
    exceeds_market_limit = (
        market_limit_pct is not None
        and item.max_amount > config.principal * market_limit_pct
    )
    if exceeds_principal or exceeds_market_limit:
        checks.append(
            QualityCheck(
                code="position_limit_exceeded",
                severity="error",
                message="Max amount exceeds principal or configured position limit.",
                symbol=item.symbol,
            )
        )


def _position_limit_pct(market: str, config: AppConfig) -> float | None:
    if market == "A_SHARE":
        return config.max_single_position_pct
    if market in {"A_ETF", "HK_ETF"}:
        return config.max_etf_position_pct
    return None


def _check_lot_size(item: Candidate, checks: list[QualityCheck]) -> None:
    if item.market not in {"A_SHARE", "A_ETF"} or item.suggested_shares is None:
        return
    if item.suggested_shares % 100 != 0:
        checks.append(
            QualityCheck(
                code="lot_size_violation",
                severity="error",
                message="A-share and A-ETF suggested shares must use 100-share lots.",
                symbol=item.symbol,
            )
        )


def _check_prohibited_promises(
    output: ModelOutput, checks: list[QualityCheck]
) -> None:
    texts = [output.model_commentary]
    for item in [*output.candidates, *output.holdings_review]:
        texts.extend([item.invalid_condition, item.rationale, item.risk])

    if any(phrase in text for text in texts for phrase in PROHIBITED_PROMISES):
        checks.append(
            QualityCheck(
                code="prohibited_promise",
                severity="error",
                message="Output contains prohibited promise language.",
            )
        )


def _status_for(checks: list[QualityCheck]) -> str:
    if any(check.severity == "error" for check in checks):
        return "blocked"
    if any(check.severity == "warning" for check in checks):
        return "needs_review"
    return "pass"
