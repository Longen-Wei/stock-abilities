from dataclasses import dataclass, field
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
    notes: str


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
    raw_payload: dict = field(default_factory=dict)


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


def parse_iso_date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def parse_string(value: object) -> str:
    return str(value or "").strip()


def parse_optional_float(value: object) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def parse_optional_int(value: object) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def candidate_from_dict(raw: dict) -> Candidate:
    return Candidate(
        symbol=parse_string(raw["symbol"]),
        name=parse_string(raw["name"]),
        market=parse_string(raw["market"]),
        label=parse_string(raw["label"]),
        buy_range_low=parse_optional_float(raw.get("buy_range_low")),
        buy_range_high=parse_optional_float(raw.get("buy_range_high")),
        max_amount=parse_optional_float(raw.get("max_amount")),
        suggested_shares=parse_optional_int(raw.get("suggested_shares")),
        stop_loss=parse_optional_float(raw.get("stop_loss")),
        invalid_condition=parse_string(raw.get("invalid_condition")),
        rationale=parse_string(raw.get("rationale")),
        risk=parse_string(raw.get("risk")),
    )


def _data_status_from_dict(raw: dict) -> DataStatus:
    return DataStatus(
        source=parse_string(raw["source"]),
        data_date=parse_iso_date(raw["data_date"]),
        expected_trading_date=parse_iso_date(raw["expected_trading_date"]),
        freshness=parse_string(raw["freshness"]),
        note=parse_string(raw.get("note")),
    )


def model_output_from_dict(raw: dict) -> ModelOutput:
    return ModelOutput(
        report_date=parse_iso_date(raw["report_date"]),
        summary_label=parse_string(raw["summary_label"]),
        data_status=_data_status_from_dict(raw["data_status"]),
        candidates=[
            candidate_from_dict(candidate) for candidate in raw.get("candidates", [])
        ],
        holdings_review=[
            candidate_from_dict(candidate)
            for candidate in raw.get("holdings_review", [])
        ],
        model_commentary=parse_string(raw.get("model_commentary")),
        raw_payload=dict(raw.get("raw_payload") or {}),
    )
