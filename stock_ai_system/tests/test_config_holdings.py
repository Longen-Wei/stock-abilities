from datetime import date
from pathlib import Path

import pytest

from stock_ai.config import load_config
from stock_ai.holdings import load_holdings


def test_load_config_reads_non_sensitive_defaults(tmp_path):
    (tmp_path / "config.yaml").write_text(
        "account:\n"
        "  principal: 10000\n"
        "  max_positions: 3\n"
        "  max_single_position_pct: 0.4\n"
        "  max_etf_position_pct: 0.6\n"
        "  default_stop_loss_pct: 0.1\n"
        "markets:\n"
        "  - A_SHARE\n"
        "  - A_ETF\n"
        "  - HK_ETF\n"
        "data_sources:\n"
        "  primary: tushare\n"
        "  fallbacks:\n"
        "    - a-stock-data\n"
        "    - tencent\n"
        "    - eastmoney\n"
        "reports:\n"
        "  output_dir: reports\n",
        encoding="utf-8",
    )

    config = load_config(tmp_path)

    assert config.principal == 10000
    assert config.max_positions == 3
    assert config.max_single_position_pct == 0.4
    assert config.max_etf_position_pct == 0.6
    assert config.markets == ["A_SHARE", "A_ETF", "HK_ETF"]
    assert config.primary_data_source == "tushare"
    assert config.fallback_data_sources == ["a-stock-data", "tencent", "eastmoney"]
    assert config.report_output_dir == "reports"


def test_load_config_rejects_embedded_secret_keys(tmp_path):
    (tmp_path / "config.yaml").write_text(
        "principal: 10000\n"
        "tushare_token: should-not-be-here\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="TUSHARE_TOKEN"):
        load_config(tmp_path)


def test_load_config_rejects_nested_secret_keys(tmp_path):
    (tmp_path / "config.yaml").write_text(
        "account:\n"
        "  principal: 10000\n"
        "  max_positions: 3\n"
        "  max_single_position_pct: 0.4\n"
        "  max_etf_position_pct: 0.6\n"
        "  default_stop_loss_pct: 0.1\n"
        "markets:\n"
        "  - A_SHARE\n"
        "data_sources:\n"
        "  primary: tushare\n"
        "  tushare_token: should-not-be-here\n"
        "reports:\n"
        "  output_dir: reports\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="TUSHARE_TOKEN"):
        load_config(tmp_path)


def test_load_holdings_reads_empty_holdings_file(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n",
        encoding="utf-8",
    )

    holdings = load_holdings(tmp_path)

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
    assert holdings[0].name == "沪深300ETF"
    assert holdings[0].market == "A_ETF"
    assert holdings[0].quantity == 100
    assert holdings[0].cost_price == 3.5
    assert holdings[0].buy_date == date(2026, 6, 1)
    assert holdings[0].notes == "starter"


def test_load_holdings_rejects_malformed_row(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n"
        "510300,沪深300ETF,A_ETF,100,3.50\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="holdings.csv row 2"):
        load_holdings(tmp_path)
