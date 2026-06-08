from datetime import date

from stock_ai.models import (
    AppConfig,
    Candidate,
    DataStatus,
    Holding,
    ModelOutput,
    model_output_from_dict,
)
from stock_ai.quality import validate_model_output


def _config() -> AppConfig:
    return AppConfig(
        principal=10000,
        max_positions=3,
        max_single_position_pct=0.4,
        max_etf_position_pct=0.6,
        default_stop_loss_pct=0.1,
        markets=["A_SHARE", "A_ETF", "HK_ETF"],
        primary_data_source="tushare",
        fallback_data_sources=["a-stock-data", "tencent"],
        report_output_dir="reports",
    )


def _fresh_status() -> DataStatus:
    return DataStatus(
        source="tushare",
        data_date=date(2026, 6, 8),
        expected_trading_date=date(2026, 6, 8),
        freshness="fresh",
    )


def _buy_candidate(**overrides) -> Candidate:
    values = {
        "symbol": "600000",
        "name": "浦发银行",
        "market": "A_SHARE",
        "label": "买入",
        "buy_range_low": 10.0,
        "buy_range_high": 11.0,
        "max_amount": 3000,
        "suggested_shares": 200,
        "stop_loss": 9.5,
        "invalid_condition": "跌破9.5",
        "rationale": "估值修复",
        "risk": "波动风险",
    }
    values.update(overrides)
    return Candidate(**values)


def _output(**overrides) -> ModelOutput:
    values = {
        "report_date": date(2026, 6, 8),
        "summary_label": "空仓等待",
        "data_status": _fresh_status(),
        "candidates": [],
        "holdings_review": [],
        "model_commentary": "",
        "raw_payload": {},
    }
    values.update(overrides)
    return ModelOutput(**values)


def _check_codes(result):
    return {check.code for check in result.checks}


def test_stale_data_blocks_buy_candidate_label():
    output = _output(
        data_status=DataStatus(
            source="tushare",
            data_date=date(2026, 6, 7),
            expected_trading_date=date(2026, 6, 8),
            freshness="stale",
        ),
        candidates=[_buy_candidate()],
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "stale_data_buy_blocked" in _check_codes(result)
    assert "data_freshness_warning" not in _check_codes(result)


def test_stale_data_blocks_buy_summary_label():
    output = _output(
        data_status=DataStatus(
            source="tushare",
            data_date=date(2026, 6, 8),
            expected_trading_date=date(2026, 6, 8),
            freshness="delayed",
        ),
        summary_label="买入",
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "stale_data_buy_blocked" in _check_codes(result)


def test_degraded_data_with_wait_summary_needs_review():
    output = _output(
        data_status=DataStatus(
            source="tushare",
            data_date=date(2026, 6, 7),
            expected_trading_date=date(2026, 6, 8),
            freshness="delayed",
        ),
        summary_label="空仓等待",
        candidates=[
            Candidate(symbol="600000", name="浦发银行", market="A_SHARE", label="空仓等待")
        ],
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "needs_review"
    assert [check.code for check in result.checks] == ["data_freshness_warning"]
    assert result.checks[0].severity == "warning"


def test_empty_holdings_blocks_exit_summary_and_unheld_exit_labels():
    output = _output(
        summary_label="持有",
        candidates=[
            Candidate(symbol="600000", name="浦发银行", market="A_SHARE", label="卖出"),
            Candidate(symbol="510300", name="沪深300ETF", market="A_ETF", label="持有"),
        ],
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert {
        "empty_portfolio_exit_summary",
        "no_holding_for_exit_label",
    } <= _check_codes(result)


def test_exit_candidate_label_requires_matching_holding_symbol():
    output = _output(
        holdings_review=[
            Candidate(symbol="600000", name="浦发银行", market="A_SHARE", label="卖出")
        ],
    )
    holdings = [
        Holding(
            symbol="510300",
            name="沪深300ETF",
            market="A_ETF",
            quantity=100,
            cost_price=3.5,
            buy_date=date(2026, 6, 1),
            notes="starter",
        )
    ]

    result = validate_model_output(output, holdings=holdings, config=_config())

    assert result.status == "blocked"
    assert "no_holding_for_exit_label" in _check_codes(result)


def test_buy_labels_require_risk_and_sizing_fields():
    output = _output(
        candidates=[
            _buy_candidate(max_amount=None, invalid_condition="", risk=""),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "buy_missing_required_fields" in _check_codes(result)


def test_buy_labels_treat_whitespace_risk_and_invalid_condition_as_missing():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600001", risk="   "),
            _buy_candidate(symbol="600002", invalid_condition="\t\n"),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    missing_checks = [
        check for check in result.checks if check.code == "buy_missing_required_fields"
    ]
    assert {check.symbol for check in missing_checks} == {"600001", "600002"}


def test_buy_labels_require_non_empty_rationale():
    output = _output(candidates=[_buy_candidate(rationale="   ")])

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "buy_missing_required_fields" in _check_codes(result)


def test_summary_buy_without_valid_buy_candidate_is_blocked():
    output = _output(summary_label="买入")

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "summary_buy_without_candidate" in _check_codes(result)


def test_summary_buy_with_invalid_buy_candidate_is_blocked():
    output = _output(
        summary_label="买入",
        candidates=[_buy_candidate(rationale="")],
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "summary_buy_without_candidate" in _check_codes(result)


def test_summary_buy_with_valid_buy_candidate_is_allowed():
    output = _output(summary_label="买入", candidates=[_buy_candidate()])

    result = validate_model_output(output, holdings=[], config=_config())

    assert "summary_buy_without_candidate" not in _check_codes(result)


def test_buy_numeric_fields_must_be_positive_and_ordered():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600001", buy_range_low=0),
            _buy_candidate(symbol="600002", buy_range_low=12, buy_range_high=11),
            _buy_candidate(symbol="600003", max_amount=0),
            _buy_candidate(symbol="600004", suggested_shares=0),
            _buy_candidate(symbol="600005", stop_loss=11),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    invalid_checks = [
        check for check in result.checks if check.code == "buy_invalid_numeric_fields"
    ]
    assert {check.symbol for check in invalid_checks} == {
        "600001",
        "600002",
        "600003",
        "600004",
        "600005",
    }


def test_buy_numeric_fields_must_be_finite():
    output = model_output_from_dict(
        {
            "report_date": "2026-06-08",
            "summary_label": "空仓等待",
            "data_status": {
                "source": "tushare",
                "data_date": "2026-06-08",
                "expected_trading_date": "2026-06-08",
                "freshness": "fresh",
            },
            "candidates": [
                {
                    "symbol": "600001",
                    "name": "浦发银行",
                    "market": "A_SHARE",
                    "label": "买入",
                    "buy_range_low": "NaN",
                    "buy_range_high": "11.0",
                    "max_amount": "3000",
                    "suggested_shares": "200",
                    "stop_loss": "9.5",
                    "invalid_condition": "跌破9.5",
                    "rationale": "估值修复",
                    "risk": "波动风险",
                },
                {
                    "symbol": "600002",
                    "name": "沪深300ETF",
                    "market": "A_ETF",
                    "label": "买入",
                    "buy_range_low": "3.5",
                    "buy_range_high": "Infinity",
                    "max_amount": "3000",
                    "suggested_shares": "200",
                    "stop_loss": "-Infinity",
                    "invalid_condition": "跌破3.3",
                    "rationale": "低估修复",
                    "risk": "波动风险",
                },
            ],
        }
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    invalid_checks = [
        check for check in result.checks if check.code == "buy_invalid_numeric_fields"
    ]
    assert {check.symbol for check in invalid_checks} == {"600001", "600002"}


def test_malformed_optional_numeric_strings_block_as_missing_fields():
    output = model_output_from_dict(
        {
            "report_date": "2026-06-08",
            "summary_label": "空仓等待",
            "data_status": {
                "source": "tushare",
                "data_date": "2026-06-08",
                "expected_trading_date": "2026-06-08",
                "freshness": "fresh",
            },
            "candidates": [
                {
                    "symbol": "600001",
                    "name": "浦发银行",
                    "market": "A_SHARE",
                    "label": "买入",
                    "buy_range_low": "10.0",
                    "buy_range_high": "11.0",
                    "max_amount": "abc",
                    "suggested_shares": "200",
                    "stop_loss": "9.5",
                    "invalid_condition": "跌破9.5",
                    "rationale": "估值修复",
                    "risk": "波动风险",
                }
            ],
        }
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert output.candidates[0].max_amount is None
    assert "buy_missing_required_fields" in _check_codes(result)


def test_buy_entries_must_not_exceed_max_positions():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600001", max_amount=1000),
            _buy_candidate(symbol="600002", max_amount=1000),
            _buy_candidate(symbol="600003", max_amount=1000),
            _buy_candidate(symbol="600004", max_amount=1000),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "max_positions_exceeded" in _check_codes(result)


def test_max_positions_includes_existing_holding_symbols():
    output = _output(candidates=[_buy_candidate(symbol="600004", max_amount=1000)])
    holdings = [
        Holding("600001", "持仓1", "A_SHARE", 100, 10.0, date(2026, 6, 1), ""),
        Holding("600002", "持仓2", "A_SHARE", 100, 10.0, date(2026, 6, 1), ""),
        Holding("600003", "持仓3", "A_SHARE", 100, 10.0, date(2026, 6, 1), ""),
    ]

    result = validate_model_output(output, holdings=holdings, config=_config())

    assert result.status == "blocked"
    assert "max_positions_exceeded" in _check_codes(result)


def test_aggregate_buy_max_amount_must_not_exceed_principal():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600001", max_amount=3000),
            _buy_candidate(symbol="600002", max_amount=3000),
            _buy_candidate(symbol="600003", max_amount=3000),
        ],
        holdings_review=[
            _buy_candidate(
                symbol="600004",
                market="HK_ETF",
                max_amount=1500,
                suggested_shares=150,
            )
        ],
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "principal_exceeded" in _check_codes(result)


def test_principal_limit_includes_existing_holding_exposure():
    output = _output(candidates=[_buy_candidate(symbol="600002", max_amount=1500)])
    holdings = [
        Holding("600001", "持仓1", "A_SHARE", 3000, 3.0, date(2026, 6, 1), "")
    ]

    result = validate_model_output(output, holdings=holdings, config=_config())

    assert result.status == "blocked"
    assert "principal_exceeded" in _check_codes(result)


def test_max_amount_must_not_exceed_principal_or_market_position_limits():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600000", market="A_SHARE", max_amount=5000),
            _buy_candidate(symbol="510300", market="A_ETF", max_amount=7000),
            _buy_candidate(symbol="2800", market="HK_ETF", max_amount=11000, suggested_shares=150),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "position_limit_exceeded" in _check_codes(result)


def test_a_share_and_a_etf_suggested_shares_must_use_100_share_lots():
    output = _output(
        candidates=[
            _buy_candidate(symbol="600000", market="A_SHARE", suggested_shares=150),
            _buy_candidate(symbol="510300", market="A_ETF", suggested_shares=250),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "lot_size_violation" in _check_codes(result)


def test_hk_etf_does_not_require_100_share_lots():
    output = _output(
        candidates=[
            _buy_candidate(symbol="2800", market="HK_ETF", suggested_shares=150),
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "pass"


def test_valid_fresh_buy_candidate_passes():
    output = model_output_from_dict(
        {
            "report_date": "2026-06-08",
            "summary_label": "空仓等待",
            "data_status": {
                "source": "tushare",
                "data_date": "2026-06-08",
                "expected_trading_date": "2026-06-08",
                "freshness": "fresh",
            },
            "candidates": [
                {
                    "symbol": "600000",
                    "name": "浦发银行",
                    "market": "A_SHARE",
                    "label": "买入",
                    "buy_range_low": "10.0",
                    "buy_range_high": "11.0",
                    "max_amount": "3000",
                    "suggested_shares": "200",
                    "stop_loss": "9.5",
                    "invalid_condition": "跌破9.5",
                    "rationale": "估值修复",
                    "risk": "波动风险",
                }
            ],
        }
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "pass"
    assert result.checks == []


def test_whitespace_padded_parsed_fields_validate_cleanly():
    output = model_output_from_dict(
        {
            "report_date": "2026-06-08",
            "summary_label": " 空仓等待 ",
            "data_status": {
                "source": " tushare ",
                "data_date": "2026-06-08",
                "expected_trading_date": "2026-06-08",
                "freshness": " fresh ",
            },
            "candidates": [
                {
                    "symbol": " 510300 ",
                    "name": " 沪深300ETF ",
                    "market": " A_ETF ",
                    "label": " 买入 ",
                    "buy_range_low": "3.50",
                    "buy_range_high": "3.80",
                    "max_amount": "3000",
                    "suggested_shares": "200",
                    "stop_loss": "3.30",
                    "invalid_condition": " 跌破3.30 ",
                    "rationale": " 低估修复 ",
                    "risk": " 跟踪误差 ",
                }
            ],
            "model_commentary": " 等待确认 ",
        }
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert output.summary_label == "空仓等待"
    assert output.data_status.source == "tushare"
    assert output.data_status.freshness == "fresh"
    assert output.candidates[0].symbol == "510300"
    assert output.candidates[0].market == "A_ETF"
    assert output.candidates[0].label == "买入"
    assert result.status == "pass"


def test_existing_holding_can_receive_hold_label():
    output = _output(
        summary_label="持有",
        holdings_review=[
            Candidate(symbol="510300", name="沪深300ETF", market="A_ETF", label="持有")
        ],
    )
    holdings = [
        Holding(
            symbol="510300",
            name="沪深300ETF",
            market="A_ETF",
            quantity=100,
            cost_price=3.5,
            buy_date=date(2026, 6, 1),
            notes="starter",
        )
    ]

    result = validate_model_output(output, holdings=holdings, config=_config())

    assert result.status == "pass"


def test_prohibited_promise_phrases_are_blocked():
    output = _output(
        candidates=[
            _buy_candidate(
                rationale="这个标的保证收益，稳赚不赔，一定上涨，确定上涨",
                risk="无风险，零风险，保本，不会亏",
            )
        ],
        model_commentary="技术形态必涨",
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert "prohibited_promise" in _check_codes(result)


def test_unknown_labels_and_out_of_scope_markets_are_blocked():
    output = _output(
        candidates=[
            Candidate(symbol="SPY", name="SPY ETF", market="US_ETF", label="加仓")
        ]
    )

    result = validate_model_output(output, holdings=[], config=_config())

    assert result.status == "blocked"
    assert {"unknown_label", "market_out_of_scope"} <= _check_codes(result)
