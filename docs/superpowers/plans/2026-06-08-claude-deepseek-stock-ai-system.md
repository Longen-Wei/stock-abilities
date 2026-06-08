# Claude DeepSeek Stock AI System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local CLI stock-assistant system where Claude Code + DeepSeek V4 Pro generate daily A-share/A-share ETF/HK ETF analysis and Codex-style deterministic checks gate the final Markdown and Excel reports.

**Architecture:** Python CLI under `stock_ai_system/stock_ai/` loads config and `holdings.csv`, resolves the expected trading date, calls `claude-deepseek` or a fixture JSON, validates the model output with deterministic rules, then writes `summary.md` and `report.xlsx`. Claude/DeepSeek owns analysis; local Python owns schema, orchestration, quality checks, report writing, and scheduler support.

**Tech Stack:** Python 3 via `/Users/xiaoweibubailan/anaconda3/bin/python`, `pytest`, `PyYAML`, `openpyxl`, optional `tushare` through `TUSHARE_TOKEN`, shell scripts, macOS LaunchAgent plist generation.

---

## Source Spec

Use this spec as the source of truth:

- `docs/superpowers/specs/2026-06-08-claude-deepseek-stock-ai-system-design.md`

Do not write the user's Tushare token to any file. Read it only from `TUSHARE_TOKEN`.

## File Map

- Create `stock_ai_system/config.yaml`: non-sensitive runtime configuration.
- Create `stock_ai_system/data/holdings.csv`: empty holdings table with headers.
- Create `stock_ai_system/prompts/claude_deepseek_daily.md`: strict Claude/DeepSeek daily prompt.
- Create `stock_ai_system/scripts/run_daily.sh`: user-facing daily command.
- Create `stock_ai_system/scripts/install_launchd.sh`: user-run scheduler installer.
- Create `stock_ai_system/stock_ai/__init__.py`: package marker and version.
- Create `stock_ai_system/stock_ai/models.py`: dataclasses and JSON conversion helpers.
- Create `stock_ai_system/stock_ai/config.py`: config loader.
- Create `stock_ai_system/stock_ai/holdings.py`: holdings CSV loader.
- Create `stock_ai_system/stock_ai/market_calendar.py`: expected trading date resolver.
- Create `stock_ai_system/stock_ai/claude_runner.py`: prompt rendering, CLI invocation, JSON extraction.
- Create `stock_ai_system/stock_ai/quality.py`: deterministic Codex quality checks.
- Create `stock_ai_system/stock_ai/reports.py`: Markdown and Excel report writer.
- Create `stock_ai_system/stock_ai/schedule.py`: LaunchAgent plist rendering.
- Create `stock_ai_system/stock_ai/cli.py`: `run` and `install-schedule` commands.
- Create `stock_ai_system/tests/`: focused pytest coverage.
- Create `stock_ai_system/tests/fixtures/`: model output fixtures for offline verification.

Run all tests from repository root with:

```bash
/Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests -q
```

---

### Task 1: Scaffold Config And Holdings

**Files:**
- Create: `stock_ai_system/stock_ai/__init__.py`
- Create: `stock_ai_system/stock_ai/models.py`
- Create: `stock_ai_system/stock_ai/config.py`
- Create: `stock_ai_system/stock_ai/holdings.py`
- Create: `stock_ai_system/config.yaml`
- Create: `stock_ai_system/data/holdings.csv`
- Test: `stock_ai_system/tests/test_config_holdings.py`

- [ ] **Step 1: Write the failing config and holdings tests**

Create `stock_ai_system/tests/test_config_holdings.py` with:

```python
from pathlib import Path

from stock_ai.config import load_config
from stock_ai.holdings import load_holdings


def test_load_config_reads_non_sensitive_defaults(tmp_path: Path):
    (tmp_path / "config.yaml").write_text(
        """
account:
  principal: 10000
  max_positions: 3
  max_single_position_pct: 0.4
  max_etf_position_pct: 0.6
  default_stop_loss_pct: 0.1
markets:
  - A_SHARE
  - A_ETF
  - HK_ETF
data_sources:
  primary: tushare
  fallbacks:
    - a-stock-data
    - tencent
    - eastmoney
reports:
  output_dir: reports
""",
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


def test_load_config_rejects_embedded_tushare_token(tmp_path: Path):
    (tmp_path / "config.yaml").write_text(
        """
account:
  principal: 10000
  max_positions: 3
  max_single_position_pct: 0.4
  max_etf_position_pct: 0.6
  default_stop_loss_pct: 0.1
markets: [A_SHARE]
data_sources:
  primary: tushare
  fallbacks: []
reports:
  output_dir: reports
tushare_token: abc123
""",
        encoding="utf-8",
    )

    try:
        load_config(tmp_path)
    except ValueError as exc:
        assert "TUSHARE_TOKEN" in str(exc)
    else:
        raise AssertionError("load_config accepted an embedded token")


def test_load_empty_holdings_file(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n",
        encoding="utf-8",
    )

    holdings = load_holdings(tmp_path)

    assert holdings == []


def test_load_holdings_parses_rows(tmp_path: Path):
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
```

- [ ] **Step 2: Run the tests and verify they fail because the package does not exist**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_config_holdings.py -q
```

Expected: `ModuleNotFoundError: No module named 'stock_ai'`.

- [ ] **Step 3: Create the minimal package, config, and holdings implementation**

Create `stock_ai_system/stock_ai/__init__.py` with:

```python
__version__ = "0.1.0"
```

Create `stock_ai_system/stock_ai/models.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class AppConfig:
    principal: int
    max_positions: int
    max_single_position_pct: float
    max_etf_position_pct: float
    default_stop_loss_pct: float
    markets: list[str]
    primary_data_source: str
    fallback_data_sources: list[str]
    report_output_dir: str


@dataclass(frozen=True)
class Holding:
    symbol: str
    name: str
    market: str
    quantity: int
    cost_price: float
    buy_date: date
    notes: str = ""
```

Create `stock_ai_system/stock_ai/config.py` with:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from stock_ai.models import AppConfig


FORBIDDEN_SECRET_KEYS = {"tushare_token", "token", "api_key", "secret"}


def _reject_embedded_secrets(raw: dict[str, Any]) -> None:
    lowered = {str(key).lower() for key in raw}
    forbidden = lowered & FORBIDDEN_SECRET_KEYS
    if forbidden:
        names = ", ".join(sorted(forbidden))
        raise ValueError(f"Do not store {names} in config; use TUSHARE_TOKEN environment variable")


def load_config(root: Path) -> AppConfig:
    config_path = root / "config.yaml"
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("config.yaml must contain a mapping")
    _reject_embedded_secrets(raw)

    account = raw.get("account") or {}
    data_sources = raw.get("data_sources") or {}
    reports = raw.get("reports") or {}

    return AppConfig(
        principal=int(account["principal"]),
        max_positions=int(account["max_positions"]),
        max_single_position_pct=float(account["max_single_position_pct"]),
        max_etf_position_pct=float(account["max_etf_position_pct"]),
        default_stop_loss_pct=float(account["default_stop_loss_pct"]),
        markets=list(raw["markets"]),
        primary_data_source=str(data_sources["primary"]),
        fallback_data_sources=list(data_sources.get("fallbacks") or []),
        report_output_dir=str(reports["output_dir"]),
    )
```

Create `stock_ai_system/stock_ai/holdings.py` with:

```python
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from stock_ai.models import Holding


REQUIRED_COLUMNS = ["symbol", "name", "market", "quantity", "cost_price", "buy_date", "notes"]


def load_holdings(root: Path) -> list[Holding]:
    path = root / "data" / "holdings.csv"
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != REQUIRED_COLUMNS:
            raise ValueError(f"holdings.csv columns must be {REQUIRED_COLUMNS}")
        holdings: list[Holding] = []
        for row in reader:
            if not row["symbol"].strip():
                continue
            holdings.append(
                Holding(
                    symbol=row["symbol"].strip(),
                    name=row["name"].strip(),
                    market=row["market"].strip(),
                    quantity=int(row["quantity"]),
                    cost_price=float(row["cost_price"]),
                    buy_date=date.fromisoformat(row["buy_date"]),
                    notes=row.get("notes", "").strip(),
                )
            )
    return holdings
```

Create `stock_ai_system/config.yaml` with:

```yaml
account:
  principal: 10000
  max_positions: 3
  max_single_position_pct: 0.4
  max_etf_position_pct: 0.6
  default_stop_loss_pct: 0.1
markets:
  - A_SHARE
  - A_ETF
  - HK_ETF
data_sources:
  primary: tushare
  fallbacks:
    - a-stock-data
    - tencent
    - eastmoney
reports:
  output_dir: reports
```

Create `stock_ai_system/data/holdings.csv` with:

```csv
symbol,name,market,quantity,cost_price,buy_date,notes
```

- [ ] **Step 4: Run the tests and verify they pass**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_config_holdings.py -q
```

Expected: `4 passed`.

- [ ] **Step 5: Commit Task 1**

```bash
git add stock_ai_system/stock_ai/__init__.py stock_ai_system/stock_ai/models.py stock_ai_system/stock_ai/config.py stock_ai_system/stock_ai/holdings.py stock_ai_system/config.yaml stock_ai_system/data/holdings.csv stock_ai_system/tests/test_config_holdings.py
git commit -m "feat: scaffold stock AI config and holdings"
```

---

### Task 2: Add Model Schema And Quality Gates

**Files:**
- Modify: `stock_ai_system/stock_ai/models.py`
- Create: `stock_ai_system/stock_ai/quality.py`
- Test: `stock_ai_system/tests/test_quality.py`

- [ ] **Step 1: Write failing quality gate tests**

Create `stock_ai_system/tests/test_quality.py` with:

```python
from datetime import date

from stock_ai.models import AppConfig, Candidate, DataStatus, Holding, ModelOutput
from stock_ai.quality import validate_model_output


def config() -> AppConfig:
    return AppConfig(
        principal=10000,
        max_positions=3,
        max_single_position_pct=0.4,
        max_etf_position_pct=0.6,
        default_stop_loss_pct=0.1,
        markets=["A_SHARE", "A_ETF", "HK_ETF"],
        primary_data_source="tushare",
        fallback_data_sources=["a-stock-data", "tencent", "eastmoney"],
        report_output_dir="reports",
    )


def buy_candidate(**overrides) -> Candidate:
    values = {
        "symbol": "510300",
        "name": "沪深300ETF",
        "market": "A_ETF",
        "label": "买入",
        "buy_range_low": 3.5,
        "buy_range_high": 3.7,
        "max_amount": 3000.0,
        "suggested_shares": 800,
        "stop_loss": 3.25,
        "invalid_condition": "跌破20日均线",
        "rationale": "趋势修复且成交额放大",
        "risk": "指数回落会压制ETF",
    }
    values.update(overrides)
    return Candidate(**values)


def output(data_date: date, expected: date, candidates: list[Candidate], label: str = "空仓等待") -> ModelOutput:
    return ModelOutput(
        report_date=expected,
        summary_label=label,
        data_status=DataStatus(
            source="tushare",
            data_date=data_date,
            expected_trading_date=expected,
            freshness="fresh" if data_date == expected else "stale",
            note="unit test",
        ),
        candidates=candidates,
        holdings_review=[],
        model_commentary="模型草稿仅供辅助决策。",
        raw_payload={"summary_label": label},
    )


def test_stale_data_blocks_buy_label():
    result = validate_model_output(
        output(date(2026, 6, 5), date(2026, 6, 8), [buy_candidate()], label="买入"),
        holdings=[],
        config=config(),
    )

    assert result.status == "blocked"
    assert any(check.code == "stale_data_buy_blocked" for check in result.checks)


def test_empty_holdings_block_hold_or_sell_labels():
    result = validate_model_output(
        output(
            date(2026, 6, 8),
            date(2026, 6, 8),
            [buy_candidate(label="卖出")],
            label="卖出",
        ),
        holdings=[],
        config=config(),
    )

    assert result.status == "blocked"
    assert any(check.code == "no_holding_for_exit_label" for check in result.checks)


def test_buy_requires_risk_fields_and_position_limits():
    result = validate_model_output(
        output(
            date(2026, 6, 8),
            date(2026, 6, 8),
            [buy_candidate(max_amount=9000, stop_loss=None, invalid_condition="")],
            label="买入",
        ),
        holdings=[],
        config=config(),
    )

    codes = {check.code for check in result.checks}
    assert result.status == "blocked"
    assert "buy_missing_required_fields" in codes
    assert "position_limit_exceeded" in codes


def test_a_share_lot_size_must_be_100_shares():
    result = validate_model_output(
        output(date(2026, 6, 8), date(2026, 6, 8), [buy_candidate(suggested_shares=810)], label="买入"),
        holdings=[],
        config=config(),
    )

    assert result.status == "blocked"
    assert any(check.code == "lot_size_violation" for check in result.checks)


def test_valid_fresh_buy_passes_quality_checks():
    result = validate_model_output(
        output(date(2026, 6, 8), date(2026, 6, 8), [buy_candidate()], label="买入"),
        holdings=[],
        config=config(),
    )

    assert result.status == "pass"
    assert all(check.severity != "error" for check in result.checks)


def test_existing_holding_can_receive_hold_label():
    holding = Holding("510300", "沪深300ETF", "A_ETF", 100, 3.5, date(2026, 6, 1), "")
    result = validate_model_output(
        output(date(2026, 6, 8), date(2026, 6, 8), [buy_candidate(label="持有")], label="持有"),
        holdings=[holding],
        config=config(),
    )

    assert result.status == "pass"


def test_prohibited_return_promise_is_blocked():
    result = validate_model_output(
        output(
            date(2026, 6, 8),
            date(2026, 6, 8),
            [buy_candidate(rationale="保证收益，稳赚不赔")],
            label="买入",
        ),
        holdings=[],
        config=config(),
    )

    assert result.status == "blocked"
    assert any(check.code == "prohibited_promise" for check in result.checks)
```

- [ ] **Step 2: Run the tests and verify they fail because quality code is missing**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_quality.py -q
```

Expected: import failure for `Candidate`, `DataStatus`, `ModelOutput`, or `stock_ai.quality`.

- [ ] **Step 3: Extend models and implement deterministic quality checks**

Replace `stock_ai_system/stock_ai/models.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    principal: int
    max_positions: int
    max_single_position_pct: float
    max_etf_position_pct: float
    default_stop_loss_pct: float
    markets: list[str]
    primary_data_source: str
    fallback_data_sources: list[str]
    report_output_dir: str


@dataclass(frozen=True)
class Holding:
    symbol: str
    name: str
    market: str
    quantity: int
    cost_price: float
    buy_date: date
    notes: str = ""


@dataclass(frozen=True)
class DataStatus:
    source: str
    data_date: date
    expected_trading_date: date
    freshness: str
    note: str = ""


@dataclass(frozen=True)
class Candidate:
    symbol: str
    name: str
    market: str
    label: str
    buy_range_low: float | None = None
    buy_range_high: float | None = None
    max_amount: float | None = None
    suggested_shares: int | None = None
    stop_loss: float | None = None
    invalid_condition: str = ""
    rationale: str = ""
    risk: str = ""


@dataclass(frozen=True)
class ModelOutput:
    report_date: date
    summary_label: str
    data_status: DataStatus
    candidates: list[Candidate] = field(default_factory=list)
    holdings_review: list[Candidate] = field(default_factory=list)
    model_commentary: str = ""
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class QualityCheck:
    code: str
    severity: str
    message: str
    symbol: str = ""


@dataclass(frozen=True)
class QualityResult:
    status: str
    checks: list[QualityCheck]


def _date_from_payload(value: str) -> date:
    return date.fromisoformat(value)


def candidate_from_dict(raw: dict[str, Any]) -> Candidate:
    return Candidate(
        symbol=str(raw.get("symbol", "")).strip(),
        name=str(raw.get("name", "")).strip(),
        market=str(raw.get("market", "")).strip(),
        label=str(raw.get("label", "")).strip(),
        buy_range_low=_optional_float(raw.get("buy_range_low")),
        buy_range_high=_optional_float(raw.get("buy_range_high")),
        max_amount=_optional_float(raw.get("max_amount")),
        suggested_shares=_optional_int(raw.get("suggested_shares")),
        stop_loss=_optional_float(raw.get("stop_loss")),
        invalid_condition=str(raw.get("invalid_condition", "")).strip(),
        rationale=str(raw.get("rationale", "")).strip(),
        risk=str(raw.get("risk", "")).strip(),
    )


def model_output_from_dict(raw: dict[str, Any]) -> ModelOutput:
    data_status = raw["data_status"]
    return ModelOutput(
        report_date=_date_from_payload(raw["report_date"]),
        summary_label=str(raw["summary_label"]).strip(),
        data_status=DataStatus(
            source=str(data_status.get("source", "")).strip(),
            data_date=_date_from_payload(data_status["data_date"]),
            expected_trading_date=_date_from_payload(data_status["expected_trading_date"]),
            freshness=str(data_status.get("freshness", "")).strip(),
            note=str(data_status.get("note", "")).strip(),
        ),
        candidates=[candidate_from_dict(item) for item in raw.get("candidates", [])],
        holdings_review=[candidate_from_dict(item) for item in raw.get("holdings_review", [])],
        model_commentary=str(raw.get("model_commentary", "")).strip(),
        raw_payload=raw,
    )


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def _optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)
```

Create `stock_ai_system/stock_ai/quality.py` with:

```python
from __future__ import annotations

from stock_ai.models import AppConfig, Candidate, Holding, ModelOutput, QualityCheck, QualityResult


BUY_LABEL = "买入"
HOLD_LABEL = "持有"
SELL_LABEL = "卖出"
WAIT_LABEL = "空仓等待"
EXIT_LABELS = {HOLD_LABEL, SELL_LABEL}
ALLOWED_LABELS = {BUY_LABEL, HOLD_LABEL, SELL_LABEL, WAIT_LABEL}
PROHIBITED_PHRASES = ["保证收益", "稳赚", "必涨", "无风险", "稳赚不赔"]


def validate_model_output(output: ModelOutput, holdings: list[Holding], config: AppConfig) -> QualityResult:
    checks: list[QualityCheck] = []
    holding_symbols = {holding.symbol for holding in holdings}
    all_items = [*output.candidates, *output.holdings_review]

    _check_label(output.summary_label, "", checks)
    for item in all_items:
        _check_label(item.label, item.symbol, checks)
        _check_market(item, config, checks)
        _check_prohibited_text(item, checks)

    fresh = output.data_status.data_date == output.data_status.expected_trading_date and output.data_status.freshness == "fresh"
    if not fresh:
        if output.summary_label == BUY_LABEL or any(item.label == BUY_LABEL for item in all_items):
            checks.append(QualityCheck("stale_data_buy_blocked", "error", "行情日期过期时不得输出买入标签"))

    for item in all_items:
        if item.label in EXIT_LABELS and item.symbol not in holding_symbols:
            checks.append(QualityCheck("no_holding_for_exit_label", "error", "没有持仓时不得输出持有或卖出", item.symbol))
        if item.label == BUY_LABEL:
            _check_buy_fields(item, checks)
            _check_position_limit(item, config, checks)
            _check_lot_size(item, checks)

    if output.summary_label in EXIT_LABELS and not holdings:
        checks.append(QualityCheck("empty_portfolio_exit_summary", "error", "无持仓账户不得把总览标签设为持有或卖出"))

    status = _status_from_checks(checks)
    return QualityResult(status=status, checks=checks)


def _check_label(label: str, symbol: str, checks: list[QualityCheck]) -> None:
    if label not in ALLOWED_LABELS:
        checks.append(QualityCheck("unknown_label", "error", f"未知标签: {label}", symbol))


def _check_market(item: Candidate, config: AppConfig, checks: list[QualityCheck]) -> None:
    if item.market not in config.markets:
        checks.append(QualityCheck("market_out_of_scope", "error", f"市场不在范围内: {item.market}", item.symbol))


def _check_buy_fields(item: Candidate, checks: list[QualityCheck]) -> None:
    missing = []
    if item.buy_range_low is None:
        missing.append("buy_range_low")
    if item.buy_range_high is None:
        missing.append("buy_range_high")
    if item.max_amount is None:
        missing.append("max_amount")
    if item.suggested_shares is None:
        missing.append("suggested_shares")
    if item.stop_loss is None:
        missing.append("stop_loss")
    if not item.invalid_condition:
        missing.append("invalid_condition")
    if missing:
        checks.append(QualityCheck("buy_missing_required_fields", "error", "买入标签缺少字段: " + ", ".join(missing), item.symbol))


def _check_position_limit(item: Candidate, config: AppConfig, checks: list[QualityCheck]) -> None:
    if item.max_amount is None:
        return
    pct = config.max_etf_position_pct if item.market in {"A_ETF", "HK_ETF"} else config.max_single_position_pct
    limit = config.principal * pct
    if item.max_amount > limit or item.max_amount > config.principal:
        checks.append(QualityCheck("position_limit_exceeded", "error", f"推荐金额 {item.max_amount:.2f} 超过仓位上限 {limit:.2f}", item.symbol))


def _check_lot_size(item: Candidate, checks: list[QualityCheck]) -> None:
    if item.suggested_shares is None:
        return
    if item.market in {"A_SHARE", "A_ETF"} and item.suggested_shares % 100 != 0:
        checks.append(QualityCheck("lot_size_violation", "error", "A股和A股ETF股数必须是100股整数倍", item.symbol))


def _check_prohibited_text(item: Candidate, checks: list[QualityCheck]) -> None:
    text = " ".join([item.rationale, item.risk, item.invalid_condition])
    if any(phrase in text for phrase in PROHIBITED_PHRASES):
        checks.append(QualityCheck("prohibited_promise", "error", "报告不得包含收益承诺或确定性预测", item.symbol))


def _status_from_checks(checks: list[QualityCheck]) -> str:
    if any(check.severity == "error" for check in checks):
        return "blocked"
    if any(check.severity == "warning" for check in checks):
        return "needs_review"
    return "pass"
```

- [ ] **Step 4: Run quality tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_quality.py -q
```

Expected: `7 passed`.

- [ ] **Step 5: Run Task 1 and Task 2 tests together**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_config_holdings.py stock_ai_system/tests/test_quality.py -q
```

Expected: `11 passed`.

- [ ] **Step 6: Commit Task 2**

```bash
git add stock_ai_system/stock_ai/models.py stock_ai_system/stock_ai/quality.py stock_ai_system/tests/test_quality.py
git commit -m "feat: add stock AI quality gates"
```

---

### Task 3: Resolve Expected Trading Date

**Files:**
- Create: `stock_ai_system/stock_ai/market_calendar.py`
- Test: `stock_ai_system/tests/test_market_calendar.py`

- [ ] **Step 1: Write failing market calendar tests**

Create `stock_ai_system/tests/test_market_calendar.py` with:

```python
from datetime import date

from stock_ai.market_calendar import TradingDateResult, resolve_expected_trading_date


class FakeTradeCalClient:
    def trade_cal(self, exchange, start_date, end_date, is_open):
        assert exchange == "SSE"
        assert is_open == "1"
        return [
            {"cal_date": "20260604"},
            {"cal_date": "20260605"},
            {"cal_date": "20260608"},
        ]


def test_weekday_fallback_uses_today():
    result = resolve_expected_trading_date(today=date(2026, 6, 8), token=None, pro_client=None)

    assert result == TradingDateResult(date(2026, 6, 8), "weekday_fallback", "Tushare token unavailable")


def test_weekend_fallback_uses_previous_friday():
    result = resolve_expected_trading_date(today=date(2026, 6, 7), token=None, pro_client=None)

    assert result.expected_date == date(2026, 6, 5)
    assert result.source == "weekday_fallback"


def test_tushare_calendar_uses_latest_open_day():
    result = resolve_expected_trading_date(today=date(2026, 6, 8), token="from-env", pro_client=FakeTradeCalClient())

    assert result.expected_date == date(2026, 6, 8)
    assert result.source == "tushare_trade_cal"
```

- [ ] **Step 2: Run the tests and verify they fail because the module is missing**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_market_calendar.py -q
```

Expected: `ModuleNotFoundError: No module named 'stock_ai.market_calendar'`.

- [ ] **Step 3: Implement the trading date resolver**

Create `stock_ai_system/stock_ai/market_calendar.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any


@dataclass(frozen=True)
class TradingDateResult:
    expected_date: date
    source: str
    note: str


def resolve_expected_trading_date(today: date, token: str | None, pro_client: Any | None = None) -> TradingDateResult:
    if token:
        try:
            client = pro_client or _tushare_client(token)
            expected = _latest_tushare_open_day(client, today)
            if expected is not None:
                return TradingDateResult(expected, "tushare_trade_cal", "Resolved from Tushare trade calendar")
        except Exception as exc:
            fallback = _previous_weekday(today)
            return TradingDateResult(fallback, "weekday_fallback", f"Tushare trade calendar failed: {exc}")

    return TradingDateResult(_previous_weekday(today), "weekday_fallback", "Tushare token unavailable")


def _tushare_client(token: str) -> Any:
    import tushare as ts

    ts.set_token(token)
    return ts.pro_api()


def _latest_tushare_open_day(client: Any, today: date) -> date | None:
    start = today - timedelta(days=15)
    rows = client.trade_cal(
        exchange="SSE",
        start_date=start.strftime("%Y%m%d"),
        end_date=today.strftime("%Y%m%d"),
        is_open="1",
    )
    records = _records(rows)
    dates = [_parse_cal_date(row["cal_date"]) for row in records if "cal_date" in row]
    dates = [value for value in dates if value <= today]
    if not dates:
        return None
    return max(dates)


def _records(rows: Any) -> list[dict[str, Any]]:
    if hasattr(rows, "to_dict"):
        return rows.to_dict("records")
    return list(rows)


def _parse_cal_date(value: str) -> date:
    return date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def _previous_weekday(value: date) -> date:
    current = value
    while current.weekday() >= 5:
        current -= timedelta(days=1)
    return current
```

- [ ] **Step 4: Run market calendar tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_market_calendar.py -q
```

Expected: `3 passed`.

- [ ] **Step 5: Commit Task 3**

```bash
git add stock_ai_system/stock_ai/market_calendar.py stock_ai_system/tests/test_market_calendar.py
git commit -m "feat: resolve expected trading dates"
```

---

### Task 4: Add Claude DeepSeek Runner

**Files:**
- Create: `stock_ai_system/stock_ai/claude_runner.py`
- Create: `stock_ai_system/prompts/claude_deepseek_daily.md`
- Test: `stock_ai_system/tests/test_claude_runner.py`

- [ ] **Step 1: Write failing Claude runner tests**

Create `stock_ai_system/tests/test_claude_runner.py` with:

```python
from datetime import date
from pathlib import Path

from stock_ai.claude_runner import ClaudeCommandMissing, extract_model_json, render_daily_prompt
from stock_ai.models import AppConfig, Holding


def config() -> AppConfig:
    return AppConfig(10000, 3, 0.4, 0.6, 0.1, ["A_SHARE", "A_ETF", "HK_ETF"], "tushare", ["a-stock-data"], "reports")


def test_extract_model_json_between_markers():
    text = """
analysis text
MODEL_JSON_BEGIN
{"report_date":"2026-06-08","summary_label":"空仓等待"}
MODEL_JSON_END
tail
"""

    payload = extract_model_json(text)

    assert payload["summary_label"] == "空仓等待"


def test_render_daily_prompt_includes_holdings_and_expected_date(tmp_path: Path):
    template = tmp_path / "prompt.md"
    template.write_text(
        "本金: {{principal}}\n交易日: {{expected_trading_date}}\n持仓:\n{{holdings_csv}}\n市场: {{markets}}\n",
        encoding="utf-8",
    )
    holdings = [Holding("510300", "沪深300ETF", "A_ETF", 100, 3.5, date(2026, 6, 1), "starter")]

    prompt = render_daily_prompt(template, config(), holdings, date(2026, 6, 8))

    assert "本金: 10000" in prompt
    assert "交易日: 2026-06-08" in prompt
    assert "510300,沪深300ETF,A_ETF,100,3.5,2026-06-01,starter" in prompt
    assert "A_SHARE, A_ETF, HK_ETF" in prompt


def test_extract_model_json_requires_markers():
    try:
        extract_model_json("{}")
    except ValueError as exc:
        assert "MODEL_JSON_BEGIN" in str(exc)
    else:
        raise AssertionError("extract_model_json accepted unmarked JSON")


def test_missing_claude_command_error_message():
    err = ClaudeCommandMissing("claude-deepseek")

    assert "claude-deepseek" in str(err)
    assert "PATH" in str(err)
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_claude_runner.py -q
```

Expected: import failure for `stock_ai.claude_runner`.

- [ ] **Step 3: Implement Claude runner and prompt template**

Create `stock_ai_system/stock_ai/claude_runner.py` with:

```python
from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

from stock_ai.holdings import REQUIRED_COLUMNS
from stock_ai.models import AppConfig, Holding


class ClaudeCommandMissing(RuntimeError):
    def __init__(self, command: str):
        super().__init__(f"{command} was not found in PATH; install or expose claude-deepseek before running live analysis")


def find_claude_command(command: str = "claude-deepseek") -> str:
    path = shutil.which(command)
    if not path:
        raise ClaudeCommandMissing(command)
    return path


def render_daily_prompt(template_path: Path, config: AppConfig, holdings: list[Holding], expected_trading_date: date) -> str:
    template = template_path.read_text(encoding="utf-8")
    replacements = {
        "{{principal}}": str(config.principal),
        "{{markets}}": ", ".join(config.markets),
        "{{primary_data_source}}": config.primary_data_source,
        "{{fallback_data_sources}}": ", ".join(config.fallback_data_sources),
        "{{expected_trading_date}}": expected_trading_date.isoformat(),
        "{{holdings_csv}}": _holdings_csv(holdings),
    }
    prompt = template
    for key, value in replacements.items():
        prompt = prompt.replace(key, value)
    return prompt


def run_claude_prompt(prompt: str, command: str = "claude-deepseek", timeout_seconds: int = 1800) -> str:
    executable = find_claude_command(command)
    completed = subprocess.run(
        [executable, "-p", prompt],
        check=False,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
    )
    if completed.returncode != 0:
        stderr = completed.stderr.strip()
        raise RuntimeError(f"claude-deepseek failed with exit code {completed.returncode}: {stderr}")
    return completed.stdout


def extract_model_json(text: str) -> dict:
    begin = "MODEL_JSON_BEGIN"
    end = "MODEL_JSON_END"
    if begin not in text or end not in text:
        raise ValueError("Claude output must contain MODEL_JSON_BEGIN and MODEL_JSON_END markers")
    start = text.index(begin) + len(begin)
    stop = text.index(end, start)
    return json.loads(text[start:stop].strip())


def _holdings_csv(holdings: list[Holding]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(REQUIRED_COLUMNS)
    for holding in holdings:
        writer.writerow(
            [
                holding.symbol,
                holding.name,
                holding.market,
                holding.quantity,
                holding.cost_price,
                holding.buy_date.isoformat(),
                holding.notes,
            ]
        )
    return output.getvalue().strip()
```

Create `stock_ai_system/prompts/claude_deepseek_daily.md` with:

````markdown
# Claude Code + DeepSeek V4 Pro 每日辅助选股任务

你在本机 Claude Code 中运行，模型为 DeepSeek V4 Pro。你负责生成候选池、持仓复核和报告草稿；Codex 会对你的输出做确定性质检。

账户本金：{{principal}}
市场范围：{{markets}}
主数据源：{{primary_data_source}}
备用数据源：{{fallback_data_sources}}
Codex 确认的最新交易日：{{expected_trading_date}}

当前持仓 CSV：

```csv
{{holdings_csv}}
```

要求：

1. 优先使用 Tushare；如 `TUSHARE_TOKEN` 不存在或接口失败，再使用本地 A 股 skill、腾讯、东财等备用源。
2. A 股和 A 股 ETF 必须满足 100 股整数倍。
3. 当前没有持仓时，不得输出 `持有` 或 `卖出`。
4. 行情数据日期不是 Codex 确认的最新交易日时，不得输出 `买入`。
5. 港股 ETF 数据字段不足时，降级为 `空仓等待` 或观察，不强行给买入。
6. 不得写收益承诺或确定性预测。

请只在 `MODEL_JSON_BEGIN` 和 `MODEL_JSON_END` 之间输出一个 JSON 对象，其他解释放在 JSON 字段中。

JSON 字段：

```json
{
  "report_date": "YYYY-MM-DD",
  "summary_label": "买入|卖出|持有|空仓等待",
  "data_status": {
    "source": "tushare|a-stock-data|tencent|eastmoney|mixed",
    "data_date": "YYYY-MM-DD",
    "expected_trading_date": "{{expected_trading_date}}",
    "freshness": "fresh|stale|degraded",
    "note": "数据说明"
  },
  "candidates": [
    {
      "symbol": "510300",
      "name": "标的名称",
      "market": "A_SHARE|A_ETF|HK_ETF",
      "label": "买入|空仓等待",
      "buy_range_low": 0.0,
      "buy_range_high": 0.0,
      "max_amount": 0.0,
      "suggested_shares": 0,
      "stop_loss": 0.0,
      "invalid_condition": "失效条件",
      "rationale": "正向理由",
      "risk": "风险和反方观点"
    }
  ],
  "holdings_review": [],
  "model_commentary": "中文日报草稿"
}
```
````

- [ ] **Step 4: Run Claude runner tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_claude_runner.py -q
```

Expected: `4 passed`.

- [ ] **Step 5: Commit Task 4**

```bash
git add stock_ai_system/stock_ai/claude_runner.py stock_ai_system/prompts/claude_deepseek_daily.md stock_ai_system/tests/test_claude_runner.py
git commit -m "feat: add Claude DeepSeek runner"
```

---

### Task 5: Write Markdown And Excel Reports

**Files:**
- Create: `stock_ai_system/stock_ai/reports.py`
- Test: `stock_ai_system/tests/test_reports.py`

- [ ] **Step 1: Write failing report tests**

Create `stock_ai_system/tests/test_reports.py` with:

```python
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from stock_ai.models import Candidate, DataStatus, ModelOutput, QualityCheck, QualityResult
from stock_ai.reports import write_reports


def sample_output() -> ModelOutput:
    return ModelOutput(
        report_date=date(2026, 6, 8),
        summary_label="空仓等待",
        data_status=DataStatus("tushare", date(2026, 6, 8), date(2026, 6, 8), "fresh", "ok"),
        candidates=[
            Candidate(
                symbol="510300",
                name="沪深300ETF",
                market="A_ETF",
                label="空仓等待",
                rationale="等待突破确认",
                risk="成交额不足",
            )
        ],
        holdings_review=[],
        model_commentary="今日仅观察，不建议下单。",
        raw_payload={"summary_label": "空仓等待"},
    )


def test_write_reports_creates_markdown_and_excel(tmp_path: Path):
    quality = QualityResult("pass", [QualityCheck("ok", "info", "quality passed")])

    paths = write_reports(tmp_path, sample_output(), quality, raw_text="raw model text")

    assert paths.summary_md.exists()
    assert paths.report_xlsx.exists()
    text = paths.summary_md.read_text(encoding="utf-8")
    assert "空仓等待" in text
    assert "2026-06-08" in text

    workbook = load_workbook(paths.report_xlsx)
    assert workbook.sheetnames == ["summary", "candidates", "holdings_review", "quality_checks", "model_raw"]
    assert workbook["summary"]["A2"].value == "report_date"
    assert workbook["candidates"]["A2"].value == "510300"
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_reports.py -q
```

Expected: import failure for `stock_ai.reports`.

- [ ] **Step 3: Implement report writer**

Create `stock_ai_system/stock_ai/reports.py` with:

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook

from stock_ai.models import Candidate, ModelOutput, QualityResult


@dataclass(frozen=True)
class ReportPaths:
    report_dir: Path
    summary_md: Path
    report_xlsx: Path


def write_reports(root: Path, output: ModelOutput, quality: QualityResult, raw_text: str) -> ReportPaths:
    report_dir = root / "reports" / output.report_date.isoformat()
    report_dir.mkdir(parents=True, exist_ok=True)
    summary_md = report_dir / "summary.md"
    report_xlsx = report_dir / "report.xlsx"

    summary_md.write_text(_markdown(output, quality), encoding="utf-8")
    _write_workbook(report_xlsx, output, quality, raw_text)
    return ReportPaths(report_dir, summary_md, report_xlsx)


def _markdown(output: ModelOutput, quality: QualityResult) -> str:
    lines = [
        f"# 辅助选股日报 {output.report_date.isoformat()}",
        "",
        f"- 总结标签：{output.summary_label}",
        f"- 质检状态：{quality.status}",
        f"- 数据源：{output.data_status.source}",
        f"- 数据日期：{output.data_status.data_date.isoformat()}",
        f"- 应用交易日：{output.data_status.expected_trading_date.isoformat()}",
        "",
        "## 模型说明",
        "",
        output.model_commentary or "模型未提供说明。",
        "",
        "## 候选池",
        "",
    ]
    if output.candidates:
        for item in output.candidates:
            lines.extend(_candidate_lines(item))
    else:
        lines.append("无候选。")

    lines.extend(["", "## 质检结果", ""])
    for check in quality.checks:
        target = f" [{check.symbol}]" if check.symbol else ""
        lines.append(f"- {check.severity} {check.code}{target}: {check.message}")
    return "\n".join(lines) + "\n"


def _candidate_lines(item: Candidate) -> list[str]:
    return [
        f"### {item.symbol} {item.name}",
        f"- 市场：{item.market}",
        f"- 标签：{item.label}",
        f"- 买入区间：{_value(item.buy_range_low)} - {_value(item.buy_range_high)}",
        f"- 最大金额：{_value(item.max_amount)}",
        f"- 建议股数：{_value(item.suggested_shares)}",
        f"- 止损线：{_value(item.stop_loss)}",
        f"- 失效条件：{item.invalid_condition}",
        f"- 理由：{item.rationale}",
        f"- 风险：{item.risk}",
        "",
    ]


def _write_workbook(path: Path, output: ModelOutput, quality: QualityResult, raw_text: str) -> None:
    workbook = Workbook()
    summary = workbook.active
    summary.title = "summary"
    summary.append(["field", "value"])
    summary.append(["report_date", output.report_date.isoformat()])
    summary.append(["summary_label", output.summary_label])
    summary.append(["quality_status", quality.status])
    summary.append(["data_source", output.data_status.source])
    summary.append(["data_date", output.data_status.data_date.isoformat()])
    summary.append(["expected_trading_date", output.data_status.expected_trading_date.isoformat()])

    _candidate_sheet(workbook, "candidates", output.candidates)
    _candidate_sheet(workbook, "holdings_review", output.holdings_review)

    checks = workbook.create_sheet("quality_checks")
    checks.append(["code", "severity", "message", "symbol"])
    for check in quality.checks:
        checks.append([check.code, check.severity, check.message, check.symbol])

    raw = workbook.create_sheet("model_raw")
    raw.append(["raw_text"])
    raw.append([raw_text])
    raw.append(["raw_payload_json"])
    raw.append([json.dumps(output.raw_payload, ensure_ascii=False, indent=2)])

    workbook.save(path)


def _candidate_sheet(workbook: Workbook, name: str, candidates: list[Candidate]) -> None:
    sheet = workbook.create_sheet(name)
    sheet.append(
        [
            "symbol",
            "name",
            "market",
            "label",
            "buy_range_low",
            "buy_range_high",
            "max_amount",
            "suggested_shares",
            "stop_loss",
            "invalid_condition",
            "rationale",
            "risk",
        ]
    )
    for item in candidates:
        sheet.append(
            [
                item.symbol,
                item.name,
                item.market,
                item.label,
                item.buy_range_low,
                item.buy_range_high,
                item.max_amount,
                item.suggested_shares,
                item.stop_loss,
                item.invalid_condition,
                item.rationale,
                item.risk,
            ]
        )


def _value(value: object) -> str:
    return "" if value is None else str(value)
```

- [ ] **Step 4: Run report tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_reports.py -q
```

Expected: `1 passed`.

- [ ] **Step 5: Commit Task 5**

```bash
git add stock_ai_system/stock_ai/reports.py stock_ai_system/tests/test_reports.py
git commit -m "feat: write stock AI reports"
```

---

### Task 6: Add CLI Orchestration And Offline Fixture Mode

**Files:**
- Create: `stock_ai_system/stock_ai/cli.py`
- Create: `stock_ai_system/scripts/run_daily.sh`
- Create: `stock_ai_system/tests/fixtures/model_output_wait.json`
- Test: `stock_ai_system/tests/test_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Create `stock_ai_system/tests/test_cli.py` with:

```python
import json
from pathlib import Path

from stock_ai.cli import main


def write_project(root: Path) -> Path:
    (root / "data").mkdir()
    (root / "prompts").mkdir()
    (root / "config.yaml").write_text(
        """
account:
  principal: 10000
  max_positions: 3
  max_single_position_pct: 0.4
  max_etf_position_pct: 0.6
  default_stop_loss_pct: 0.1
markets: [A_SHARE, A_ETF, HK_ETF]
data_sources:
  primary: tushare
  fallbacks: [a-stock-data, tencent, eastmoney]
reports:
  output_dir: reports
""",
        encoding="utf-8",
    )
    (root / "data" / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n",
        encoding="utf-8",
    )
    (root / "prompts" / "claude_deepseek_daily.md").write_text("{{principal}} {{expected_trading_date}}", encoding="utf-8")
    fixture = root / "model_output.json"
    fixture.write_text(
        json.dumps(
            {
                "report_date": "2026-06-08",
                "summary_label": "空仓等待",
                "data_status": {
                    "source": "fixture",
                    "data_date": "2026-06-08",
                    "expected_trading_date": "2026-06-08",
                    "freshness": "fresh",
                    "note": "offline test",
                },
                "candidates": [],
                "holdings_review": [],
                "model_commentary": "今日仅观察，不建议下单。",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_cli_run_writes_reports_from_fixture(tmp_path: Path):
    fixture = write_project(tmp_path)

    exit_code = main(["run", "--root", str(tmp_path), "--today", "2026-06-08", "--model-output", str(fixture)])

    assert exit_code == 0
    assert (tmp_path / "reports" / "2026-06-08" / "summary.md").exists()
    assert (tmp_path / "reports" / "2026-06-08" / "report.xlsx").exists()


def test_cli_returns_error_when_claude_missing_without_fixture(tmp_path: Path):
    write_project(tmp_path)

    exit_code = main(["run", "--root", str(tmp_path), "--today", "2026-06-08", "--command", "definitely-missing-claude"])

    assert exit_code == 1
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_cli.py -q
```

Expected: import failure for `stock_ai.cli`.

- [ ] **Step 3: Implement CLI and daily script**

Create `stock_ai_system/stock_ai/cli.py` with:

```python
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from stock_ai.claude_runner import ClaudeCommandMissing, extract_model_json, render_daily_prompt, run_claude_prompt
from stock_ai.config import load_config
from stock_ai.holdings import load_holdings
from stock_ai.market_calendar import resolve_expected_trading_date
from stock_ai.models import model_output_from_dict
from stock_ai.quality import validate_model_output
from stock_ai.reports import write_reports


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stock-ai")
    subcommands = parser.add_subparsers(dest="command_name", required=True)

    run = subcommands.add_parser("run")
    run.add_argument("--root", default=".")
    run.add_argument("--today", default=None)
    run.add_argument("--model-output", default=None)
    run.add_argument("--command", default="claude-deepseek")
    run.add_argument("--timeout-seconds", type=int, default=1800)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command_name == "run":
        return _run(args)
    parser.error(f"unknown command {args.command_name}")
    return 2


def _run(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    today = date.fromisoformat(args.today) if args.today else date.today()

    try:
        config = load_config(root)
        holdings = load_holdings(root)
        trading = resolve_expected_trading_date(today, os.environ.get("TUSHARE_TOKEN"))

        if args.model_output:
            raw_text = Path(args.model_output).read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        else:
            prompt = render_daily_prompt(root / "prompts" / "claude_deepseek_daily.md", config, holdings, trading.expected_date)
            raw_text = run_claude_prompt(prompt, command=args.command, timeout_seconds=args.timeout_seconds)
            payload = extract_model_json(raw_text)

        payload.setdefault("data_status", {})
        payload["data_status"]["expected_trading_date"] = trading.expected_date.isoformat()
        model_output = model_output_from_dict(payload)
        quality = validate_model_output(model_output, holdings, config)
        paths = write_reports(root, model_output, quality, raw_text)

        print(f"summary: {paths.summary_md}")
        print(f"excel: {paths.report_xlsx}")
        print(f"quality: {quality.status}")
        return 0
    except ClaudeCommandMissing as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"stock-ai failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

Create `stock_ai_system/scripts/run_daily.sh` with:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON="/Users/xiaoweibubailan/anaconda3/bin/python"

cd "${ROOT_DIR}"
PYTHONPATH="${ROOT_DIR}" "${PYTHON}" -m stock_ai.cli run --root "${ROOT_DIR}" "$@"
```

Create `stock_ai_system/tests/fixtures/model_output_wait.json` with:

```json
{
  "report_date": "2026-06-08",
  "summary_label": "空仓等待",
  "data_status": {
    "source": "fixture",
    "data_date": "2026-06-08",
    "expected_trading_date": "2026-06-08",
    "freshness": "fresh",
    "note": "offline fixture"
  },
  "candidates": [],
  "holdings_review": [],
  "model_commentary": "今日仅观察，不建议下单。"
}
```

Make the script executable:

```bash
chmod +x stock_ai_system/scripts/run_daily.sh
```

- [ ] **Step 4: Run CLI tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_cli.py -q
```

Expected: `2 passed`.

- [ ] **Step 5: Run offline fixture command**

Run:

```bash
stock_ai_system/scripts/run_daily.sh --today 2026-06-08 --model-output stock_ai_system/tests/fixtures/model_output_wait.json
```

Expected output includes:

```text
summary: /Users/xiaoweibubailan/Documents/Codex/2026-06-07/superpowers-brainstorming-users-xiaoweibubailan-codex-plugins/stock_ai_system/reports/2026-06-08/summary.md
excel: /Users/xiaoweibubailan/Documents/Codex/2026-06-07/superpowers-brainstorming-users-xiaoweibubailan-codex-plugins/stock_ai_system/reports/2026-06-08/report.xlsx
quality: pass
```

- [ ] **Step 6: Commit Task 6**

```bash
git add stock_ai_system/stock_ai/cli.py stock_ai_system/scripts/run_daily.sh stock_ai_system/tests/fixtures/model_output_wait.json stock_ai_system/tests/test_cli.py
git commit -m "feat: add stock AI CLI"
```

---

### Task 7: Add Scheduler Support

**Files:**
- Create: `stock_ai_system/stock_ai/schedule.py`
- Modify: `stock_ai_system/stock_ai/cli.py`
- Create: `stock_ai_system/scripts/install_launchd.sh`
- Test: `stock_ai_system/tests/test_schedule.py`

- [ ] **Step 1: Write failing scheduler tests**

Create `stock_ai_system/tests/test_schedule.py` with:

```python
from pathlib import Path

from stock_ai.schedule import render_launch_agent_plist


def test_render_launch_agent_plist_contains_weekday_schedule():
    plist = render_launch_agent_plist(
        label="com.codex.stock-ai.daily",
        root=Path("/tmp/stock_ai_system"),
        hour=15,
        minute=35,
    )

    assert "<string>com.codex.stock-ai.daily</string>" in plist
    assert "<string>/tmp/stock_ai_system/scripts/run_daily.sh</string>" in plist
    assert "<integer>15</integer>" in plist
    assert "<integer>35</integer>" in plist
    assert plist.count("<key>Weekday</key>") == 5
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_schedule.py -q
```

Expected: import failure for `stock_ai.schedule`.

- [ ] **Step 3: Implement scheduler plist rendering and installer script**

Create `stock_ai_system/stock_ai/schedule.py` with:

```python
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape


def render_launch_agent_plist(label: str, root: Path, hour: int, minute: int) -> str:
    root_path = escape(str(root))
    label_text = escape(label)
    intervals = "\n".join(_weekday_interval(day, hour, minute) for day in range(1, 6))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{label_text}</string>
  <key>ProgramArguments</key>
  <array>
    <string>{root_path}/scripts/run_daily.sh</string>
  </array>
  <key>StartCalendarInterval</key>
  <array>
{intervals}
  </array>
  <key>StandardOutPath</key>
  <string>{root_path}/reports/launchd.out.log</string>
  <key>StandardErrorPath</key>
  <string>{root_path}/reports/launchd.err.log</string>
</dict>
</plist>
"""


def _weekday_interval(weekday: int, hour: int, minute: int) -> str:
    return f"""    <dict>
      <key>Weekday</key>
      <integer>{weekday}</integer>
      <key>Hour</key>
      <integer>{hour}</integer>
      <key>Minute</key>
      <integer>{minute}</integer>
    </dict>"""
```

Modify `stock_ai_system/stock_ai/cli.py` by adding the scheduler subcommand to `build_parser()` after the `run` parser:

```python
    schedule = subcommands.add_parser("install-schedule")
    schedule.add_argument("--root", default=".")
    schedule.add_argument("--hour", type=int, default=15)
    schedule.add_argument("--minute", type=int, default=35)
    schedule.add_argument("--label", default="com.codex.stock-ai.daily")
    schedule.add_argument("--output", default=None)
```

Modify `stock_ai_system/stock_ai/cli.py` by adding this branch to `main()` before the parser error:

```python
    if args.command_name == "install-schedule":
        return _install_schedule(args)
```

Modify `stock_ai_system/stock_ai/cli.py` by adding this function below `_run()`:

```python
def _install_schedule(args: argparse.Namespace) -> int:
    from stock_ai.schedule import render_launch_agent_plist

    root = Path(args.root).resolve()
    plist = render_launch_agent_plist(args.label, root, args.hour, args.minute)
    output = Path(args.output).expanduser() if args.output else Path.home() / "Library" / "LaunchAgents" / f"{args.label}.plist"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(plist, encoding="utf-8")
    print(f"plist: {output}")
    print("Load it with: launchctl load " + str(output))
    return 0
```

Create `stock_ai_system/scripts/install_launchd.sh` with:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON="/Users/xiaoweibubailan/anaconda3/bin/python"

cd "${ROOT_DIR}"
PYTHONPATH="${ROOT_DIR}" "${PYTHON}" -m stock_ai.cli install-schedule --root "${ROOT_DIR}" "$@"
```

Make the script executable:

```bash
chmod +x stock_ai_system/scripts/install_launchd.sh
```

- [ ] **Step 4: Run scheduler tests**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests/test_schedule.py -q
```

Expected: `1 passed`.

- [ ] **Step 5: Verify scheduler script can render to a temp file without touching home**

Run:

```bash
stock_ai_system/scripts/install_launchd.sh --output /tmp/com.codex.stock-ai.daily.plist
```

Expected output includes:

```text
plist: /tmp/com.codex.stock-ai.daily.plist
Load it with: launchctl load /tmp/com.codex.stock-ai.daily.plist
```

- [ ] **Step 6: Commit Task 7**

```bash
git add stock_ai_system/stock_ai/schedule.py stock_ai_system/stock_ai/cli.py stock_ai_system/scripts/install_launchd.sh stock_ai_system/tests/test_schedule.py
git commit -m "feat: add stock AI scheduler support"
```

---

### Task 8: End-To-End Verification And Guardrails

**Files:**
- Modify only files needed to fix failures found by these checks.

- [ ] **Step 1: Run the full test suite**

Run:

```bash
PYTHONPATH=stock_ai_system /Users/xiaoweibubailan/anaconda3/bin/python -m pytest stock_ai_system/tests -q
```

Expected: all tests pass.

- [ ] **Step 2: Run an offline daily report**

Run:

```bash
stock_ai_system/scripts/run_daily.sh --today 2026-06-08 --model-output stock_ai_system/tests/fixtures/model_output_wait.json
```

Expected:

```text
quality: pass
```

Expected files:

```text
stock_ai_system/reports/2026-06-08/summary.md
stock_ai_system/reports/2026-06-08/report.xlsx
```

- [ ] **Step 3: Verify no raw Tushare token or secret field was written**

Run:

```bash
rg -n "Tushare token|tushare_token|api_key|secret|[0-9a-f]{64}" stock_ai_system docs/superpowers/plans docs/superpowers/specs
```

Expected: no match for the raw token value. Matches for the words `tushare_token`, `api_key`, or `secret` are acceptable only inside tests or guardrail code that rejects embedded secrets.

- [ ] **Step 4: Verify stale-data buy gets blocked through CLI**

Create `/tmp/stock_ai_stale_buy.json` with:

```json
{
  "report_date": "2026-06-08",
  "summary_label": "买入",
  "data_status": {
    "source": "fixture",
    "data_date": "2026-06-05",
    "expected_trading_date": "2026-06-08",
    "freshness": "stale",
    "note": "stale fixture"
  },
  "candidates": [
    {
      "symbol": "510300",
      "name": "沪深300ETF",
      "market": "A_ETF",
      "label": "买入",
      "buy_range_low": 3.5,
      "buy_range_high": 3.7,
      "max_amount": 3000,
      "suggested_shares": 800,
      "stop_loss": 3.25,
      "invalid_condition": "跌破20日均线",
      "rationale": "测试用买入理由",
      "risk": "测试用风险"
    }
  ],
  "holdings_review": [],
  "model_commentary": "测试过期数据"
}
```

Run:

```bash
stock_ai_system/scripts/run_daily.sh --today 2026-06-08 --model-output /tmp/stock_ai_stale_buy.json
```

Expected output includes:

```text
quality: blocked
```

Expected Markdown contains `stale_data_buy_blocked`.

- [ ] **Step 5: Verify live Claude command availability without running live analysis**

Run:

```bash
which claude-deepseek
```

Expected: path such as `/Users/xiaoweibubailan/.local/bin/claude-deepseek`.

- [ ] **Step 6: Run live analysis only after offline checks pass**

Run:

```bash
stock_ai_system/scripts/run_daily.sh
```

Expected:

```text
summary: ...
excel: ...
quality: pass
```

If the output is `quality: blocked` or `quality: needs_review`, inspect `stock_ai_system/reports/<date>/summary.md` and fix the specific quality failure before claiming the live workflow is ready.

- [ ] **Step 7: Commit final verification fixes**

If any fixes were needed:

```bash
git add stock_ai_system
git commit -m "fix: harden stock AI verification"
```

If no fixes were needed, do not create an empty commit.

---

## Completion Criteria

- Full pytest suite passes.
- Offline fixture daily report writes both Markdown and Excel.
- `holdings.csv` starts empty and no-holdings logic blocks `持有` and `卖出`.
- Stale data blocks `买入`.
- Buy labels require buy range, max amount, suggested shares, stop loss, and invalid condition.
- A-share and A-share ETF share counts are multiples of 100.
- Markdown and Excel report core labels match.
- `claude-deepseek` missing from PATH produces a clear error.
- The raw Tushare token is absent from committed files and generated reports.
- The scheduler installer can render a LaunchAgent plist to a temp path without writing to the user's home directory during tests.
