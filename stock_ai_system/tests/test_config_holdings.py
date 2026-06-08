from pathlib import Path

import pytest

from stock_ai.config import load_config
from stock_ai.holdings import load_holdings


def test_load_config_reads_default_config_values():
    config = load_config(Path("stock_ai_system"))

    assert config.principal == 10000
    assert config.max_positions == 3
    assert config.max_single_position_pct == 0.4
    assert config.max_etf_position_pct == 0.6
    assert config.markets == ["A_SHARE", "A_ETF", "HK_ETF"]
    assert config.primary_data_source == "tushare"
    assert config.fallbacks == ["a-stock-data", "tencent", "eastmoney"]
    assert config.report_output_dir == "reports"


def test_load_config_rejects_embedded_secret_keys(tmp_path):
    (tmp_path / "config.yaml").write_text(
        "principal: 10000\n"
        "tushare_token: should-not-be-here\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="TUSHARE_TOKEN"):
        load_config(tmp_path)


def test_load_holdings_reads_empty_holdings_file():
    holdings = load_holdings(Path("stock_ai_system"))

    assert holdings == []


def test_load_holdings_parses_holding_row(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n"
        "510300,沪深300ETF,A_ETF,100,3.50,2026-06-01,starter\n",
        encoding="utf-8",
    )

    holdings = load_holdings(tmp_path)

    assert len(holdings) == 1
    assert holdings[0].symbol == "510300"
    assert holdings[0].quantity == 100
    assert holdings[0].cost_price == 3.5
