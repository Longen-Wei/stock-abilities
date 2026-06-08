import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "model_output_wait.json"


@pytest.fixture
def tmp_project(tmp_path):
    """Create a minimal project structure for CLI testing."""
    # config.yaml
    (tmp_path / "config.yaml").write_text(
        """account:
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
reports:
  output_dir: reports
"""
    )
    # data/holdings.csv (empty portfolio)
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "holdings.csv").write_text(
        "symbol,name,market,quantity,cost_price,buy_date,notes\n"
    )
    # prompts/claude_deepseek_daily.md (minimal template for render_daily_prompt)
    (tmp_path / "prompts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "prompts" / "claude_deepseek_daily.md").write_text(
        "principal={{principal}}\n"
        "markets={{markets}}\n"
        "primary_data_source={{primary_data_source}}\n"
        "fallback_data_sources={{fallback_data_sources}}\n"
        "expected_trading_date={{expected_trading_date}}\n"
        "holdings_csv={{holdings_csv}}\n"
    )
    return tmp_path


def test_run_with_fixture(tmp_project, monkeypatch, capsys):
    """With --model-output fixture, main returns 0 and writes reports."""
    from stock_ai.cli import main

    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)

    exit_code = main([
        "run",
        "--root", str(tmp_project),
        "--today", "2026-06-08",
        "--model-output", str(FIXTURE_PATH),
    ])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "quality:  pass" in captured.out

    reports_dir = tmp_project / "reports" / "2026-06-08"
    assert (reports_dir / "summary.md").exists()
    assert (reports_dir / "report.xlsx").exists()

    # Verify expected_trading_date override took effect.
    with open(reports_dir / "summary.md", encoding="utf-8") as f:
        summary = f.read()
    assert "2026-06-08" in summary


def test_pre_close_fixture_uses_previous_complete_trading_day(
    tmp_project, monkeypatch, capsys
):
    """Before the post-close cutoff, previous-day complete data is fresh."""
    from stock_ai.cli import main

    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)

    exit_code = main([
        "run",
        "--root", str(tmp_project),
        "--today", "2026-06-09",
        "--as-of", "2026-06-09T00:44:56",
        "--model-output", str(FIXTURE_PATH),
    ])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "quality:  pass" in captured.out

    reports_dir = tmp_project / "reports" / "2026-06-08"
    with open(reports_dir / "summary.md", encoding="utf-8") as f:
        summary = f.read()
    assert "**数据日期**：2026-06-08" in summary
    assert "**预期交易日**：2026-06-08" in summary


def test_missing_claude_command(tmp_project, monkeypatch, capsys):
    """Without fixture and with a missing command, main returns 1."""
    from stock_ai.cli import main

    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)

    exit_code = main([
        "run",
        "--root", str(tmp_project),
        "--today", "2026-06-08",
        "--command", "definitely-missing-claude",
    ])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "PATH" in captured.err


def test_unstructured_model_output_is_retried_as_json(
    tmp_project, monkeypatch, capsys
):
    """A first unstructured model response is repaired by one JSON retry."""
    from stock_ai import cli

    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    structured = (
        "MODEL_JSON_BEGIN\n"
        + json.dumps(fixture, ensure_ascii=False)
        + "\nMODEL_JSON_END"
    )
    outputs = iter(["质量检查已通过，但我忘了输出 JSON", structured])

    def fake_run_claude_prompt(prompt, command, timeout_seconds):
        return next(outputs)

    monkeypatch.setattr(cli, "run_claude_prompt", fake_run_claude_prompt)

    exit_code = cli.main([
        "run",
        "--root", str(tmp_project),
        "--today", "2026-06-08",
    ])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "quality:  pass" in captured.out


def test_python_module_entrypoint_runs_fixture(tmp_project, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).parents[1])

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "stock_ai.cli",
            "run",
            "--root",
            str(tmp_project),
            "--today",
            "2026-06-08",
            "--model-output",
            str(FIXTURE_PATH),
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )

    assert completed.returncode == 0
    assert "quality:  pass" in completed.stdout
