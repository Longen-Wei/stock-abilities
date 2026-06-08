from pathlib import Path

import yaml

from stock_ai.models import AppConfig


SECRET_KEYS = {"tushare_token", "token", "api_key", "secret"}


def load_config(root: Path) -> AppConfig:
    config_path = root / "config.yaml"
    raw_config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}

    embedded_secret_keys = {
        key for key in raw_config if str(key).lower() in SECRET_KEYS
    }
    if embedded_secret_keys:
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
