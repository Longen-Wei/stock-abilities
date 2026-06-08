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
    notes: str
