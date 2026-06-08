from pathlib import Path

import yaml

from stock_ai.models import AppConfig


SECRET_KEYS = {"tushare_token", "token", "api_key", "secret"}


def _contains_secret_key(value: object) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in SECRET_KEYS or _contains_secret_key(nested_value)
            for key, nested_value in value.items()
        )
    if isinstance(value, list):
        return any(_contains_secret_key(item) for item in value)
    return False


def load_config(root: Path) -> AppConfig:
    config_path = root / "config.yaml"
    raw_config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}

    if _contains_secret_key(raw_config):
        raise ValueError(
            "Do not store Tushare credentials in config.yaml; use the "
            "TUSHARE_TOKEN environment variable."
        )

    account = raw_config["account"]
    data_sources = raw_config["data_sources"]
    reports = raw_config["reports"]

    return AppConfig(
        principal=account["principal"],
        max_positions=account["max_positions"],
        max_single_position_pct=account["max_single_position_pct"],
        max_etf_position_pct=account["max_etf_position_pct"],
        default_stop_loss_pct=account["default_stop_loss_pct"],
        markets=raw_config["markets"],
        primary_data_source=data_sources["primary"],
        fallback_data_sources=list(data_sources.get("fallbacks") or []),
        report_output_dir=reports["output_dir"],
    )
