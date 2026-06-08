import json
import subprocess
from datetime import date
from pathlib import Path
from unittest import mock

import pytest

from stock_ai.claude_runner import (
    MODEL_JSON_BEGIN,
    MODEL_JSON_END,
    ClaudeCommandMissing,
    build_model_json_repair_prompt,
    extract_model_json,
    find_claude_command,
    render_daily_prompt,
    run_claude_prompt,
)
from stock_ai.models import AppConfig, Holding


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _config(**overrides) -> AppConfig:
    values = {
        "principal": 10000,
        "max_positions": 3,
        "max_single_position_pct": 0.4,
        "max_etf_position_pct": 0.6,
        "default_stop_loss_pct": 0.1,
        "markets": ["A_SHARE", "A_ETF", "HK_ETF"],
        "primary_data_source": "tushare",
        "fallback_data_sources": ["a-stock-data", "tencent", "eastmoney"],
        "report_output_dir": "reports",
    }
    values.update(overrides)
    return AppConfig(**values)


def _holding(**overrides) -> Holding:
    values = {
        "symbol": "510300",
        "name": "沪深300ETF",
        "market": "A_ETF",
        "quantity": 100,
        "cost_price": 3.50,
        "buy_date": date(2026, 6, 1),
        "notes": "starter",
    }
    values.update(overrides)
    return Holding(**values)


def _write_template(tmp_path: Path, template: str) -> Path:
    """Write a prompt template to a temp file and return its path."""
    path = tmp_path / "prompt.md"
    path.write_text(template, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# extract_model_json
# ---------------------------------------------------------------------------

SAMPLE_JSON = json.dumps({"report_date": "2026-06-08", "summary_label": "空仓等待"})


def test_extract_model_json_parses_json_between_markers():
    raw = f"some preamble\n{MODEL_JSON_BEGIN}\n{SAMPLE_JSON}\n{MODEL_JSON_END}\nepilogue"
    result = extract_model_json(raw)
    assert result == {"report_date": "2026-06-08", "summary_label": "空仓等待"}


def test_extract_model_json_handles_no_preamble_or_epilogue():
    raw = f"{MODEL_JSON_BEGIN}{SAMPLE_JSON}{MODEL_JSON_END}"
    result = extract_model_json(raw)
    assert result["summary_label"] == "空仓等待"


def test_extract_model_json_raises_valueerror_when_begin_missing():
    raw = f"preamble\n{SAMPLE_JSON}\n{MODEL_JSON_END}"
    with pytest.raises(ValueError, match="MODEL_JSON_BEGIN"):
        extract_model_json(raw)


def test_extract_model_json_raises_valueerror_when_end_missing():
    raw = f"{MODEL_JSON_BEGIN}\n{SAMPLE_JSON}\npostamble"
    with pytest.raises(ValueError, match="MODEL_JSON_BEGIN"):
        extract_model_json(raw)


def test_extract_model_json_raises_valueerror_when_both_markers_missing():
    raw = f"no markers here, just {SAMPLE_JSON}"
    with pytest.raises(ValueError, match="MODEL_JSON_BEGIN"):
        extract_model_json(raw)


def test_extract_model_json_raises_on_invalid_json_between_markers():
    raw = f"{MODEL_JSON_BEGIN}\nnot valid json!!\n{MODEL_JSON_END}"
    with pytest.raises(json.JSONDecodeError):
        extract_model_json(raw)


def test_extract_model_json_accepts_markdown_fenced_json_between_markers():
    raw = (
        f"{MODEL_JSON_BEGIN}\n"
        "```json\n"
        f"{SAMPLE_JSON}\n"
        "```\n"
        f"{MODEL_JSON_END}"
    )
    result = extract_model_json(raw)
    assert result == {"report_date": "2026-06-08", "summary_label": "空仓等待"}


def test_build_model_json_repair_prompt_demands_markers_and_includes_raw_output():
    prompt = build_model_json_repair_prompt("自然语言总结")

    assert MODEL_JSON_BEGIN in prompt
    assert MODEL_JSON_END in prompt
    assert "不要输出 Markdown 代码围栏" in prompt
    assert "自然语言总结" in prompt


# ---------------------------------------------------------------------------
# ClaudeCommandMissing
# ---------------------------------------------------------------------------


def test_claude_command_missing_str_contains_command_and_path():
    exc = ClaudeCommandMissing("claude-deepseek")
    message = str(exc)
    assert "claude-deepseek" in message
    assert "PATH" in message


def test_claude_command_missing_default_command_is_claude_deepseek():
    exc = ClaudeCommandMissing()
    message = str(exc)
    assert "claude-deepseek" in message


# ---------------------------------------------------------------------------
# find_claude_command
# ---------------------------------------------------------------------------


def test_find_claude_command_returns_path_when_found():
    with mock.patch("shutil.which", return_value="/usr/local/bin/claude-deepseek"):
        path = find_claude_command("claude-deepseek")
        assert path == "/usr/local/bin/claude-deepseek"


def test_find_claude_command_raises_when_not_found():
    with mock.patch("shutil.which", return_value=None):
        with pytest.raises(ClaudeCommandMissing, match="claude-deepseek"):
            find_claude_command("claude-deepseek")


def test_find_claude_command_uses_default_command():
    with mock.patch("shutil.which", return_value="/opt/bin/claude-deepseek"):
        path = find_claude_command()
        assert path == "/opt/bin/claude-deepseek"


# ---------------------------------------------------------------------------
# run_claude_prompt
# ---------------------------------------------------------------------------


def test_run_claude_prompt_returns_stdout_on_success():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=0, stdout="model output\n", stderr=""
            )
            result = run_claude_prompt("test prompt")
            assert result == "model output\n"


def test_run_claude_prompt_passes_minus_p_flag_and_prompt():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=0, stdout="ok", stderr=""
            )
            run_claude_prompt("hello world")
            run_mock.assert_called_once_with(
                ["/fake/claude-deepseek", "-p", "hello world"],
                capture_output=True,
                text=True,
                timeout=1800,
            )


def test_run_claude_prompt_default_timeout_is_1800():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=0, stdout="ok", stderr=""
            )
            run_claude_prompt("prompt")
            _, kwargs = run_mock.call_args
            assert kwargs["timeout"] == 1800


def test_run_claude_prompt_respects_custom_timeout():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=0, stdout="ok", stderr=""
            )
            run_claude_prompt("prompt", timeout_seconds=60)
            _, kwargs = run_mock.call_args
            assert kwargs["timeout"] == 60


def test_run_claude_prompt_raises_runtimeerror_on_non_zero_exit():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=1, stdout="partial", stderr="something broke"
            )
            with pytest.raises(RuntimeError, match="exited with code 1"):
                run_claude_prompt("bad prompt")


def test_run_claude_prompt_includes_stderr_in_runtime_error():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=2, stdout="", stderr="fatal error"
            )
            with pytest.raises(RuntimeError, match="fatal error"):
                run_claude_prompt("bad prompt")


def test_run_claude_prompt_raises_on_timeout():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        return_value="/fake/claude-deepseek",
    ):
        with mock.patch("subprocess.run") as run_mock:
            run_mock.side_effect = subprocess.TimeoutExpired(
                cmd=["claude-deepseek"], timeout=1
            )
            with pytest.raises(subprocess.TimeoutExpired):
                run_claude_prompt("slow prompt", timeout_seconds=1)


def test_run_claude_prompt_raises_claude_command_missing_when_not_on_path():
    with mock.patch(
        "stock_ai.claude_runner.find_claude_command",
        side_effect=ClaudeCommandMissing("claude-deepseek"),
    ):
        with pytest.raises(ClaudeCommandMissing):
            run_claude_prompt("any prompt")


# ---------------------------------------------------------------------------
# render_daily_prompt
# ---------------------------------------------------------------------------


def test_render_daily_prompt_replaces_all_placeholders(tmp_path):
    template = (
        "principal={{principal}}\n"
        "markets={{markets}}\n"
        "primary={{primary_data_source}}\n"
        "fallbacks={{fallback_data_sources}}\n"
        "date={{expected_trading_date}}\n"
        "holdings=\n{{holdings_csv}}\n"
    )
    template_path = _write_template(tmp_path, template)

    result = render_daily_prompt(
        template_path,
        config=_config(),
        holdings=[],
        expected_trading_date=date(2026, 6, 8),
    )

    assert "principal=10000" in result
    assert "markets=A_SHARE, A_ETF, HK_ETF" in result
    assert "primary=tushare" in result
    assert "fallbacks=a-stock-data, tencent, eastmoney" in result
    assert "date=2026-06-08" in result
    assert "symbol,name,market,quantity,cost_price,buy_date,notes" in result


def test_render_daily_prompt_holdings_csv_header_when_empty(tmp_path):
    template_path = _write_template(tmp_path, "{{holdings_csv}}")

    result = render_daily_prompt(
        template_path,
        config=_config(),
        holdings=[],
        expected_trading_date=date(2026, 6, 8),
    )

    lines = result.strip().split("\n")
    assert lines[0] == "symbol,name,market,quantity,cost_price,buy_date,notes"
    assert len(lines) == 1  # header only, no data rows


def test_render_daily_prompt_holdings_csv_with_multiple_holdings(tmp_path):
    template_path = _write_template(tmp_path, "{{holdings_csv}}")

    holdings = [
        _holding(symbol="510300", name="沪深300ETF", market="A_ETF", quantity=100),
        _holding(
            symbol="2800",
            name="盈富基金",
            market="HK_ETF",
            quantity=150,
            cost_price=25.0,
            buy_date=date(2026, 6, 5),
            notes="港股ETF",
        ),
    ]

    result = render_daily_prompt(
        template_path,
        config=_config(),
        holdings=holdings,
        expected_trading_date=date(2026, 6, 8),
    )

    lines = result.strip().split("\n")
    assert len(lines) == 3
    assert lines[0] == "symbol,name,market,quantity,cost_price,buy_date,notes"
    assert "510300,沪深300ETF,A_ETF,100,3.5,2026-06-01,starter" in lines[1]
    assert "2800,盈富基金,HK_ETF,150,25.0,2026-06-05,港股ETF" in lines[2]


def test_render_daily_prompt_quotes_holdings_csv_fields_with_commas(tmp_path):
    template_path = _write_template(tmp_path, "{{holdings_csv}}")

    result = render_daily_prompt(
        template_path,
        config=_config(),
        holdings=[_holding(notes="计划周期1-4周,允许复核")],
        expected_trading_date=date(2026, 6, 8),
    )

    assert '"计划周期1-4周,允许复核"' in result


def test_render_daily_prompt_replaces_fallback_with_none_when_empty(tmp_path):
    template_path = _write_template(
        tmp_path, "fallbacks={{fallback_data_sources}}"
    )

    result = render_daily_prompt(
        template_path,
        config=_config(fallback_data_sources=[]),
        holdings=[],
        expected_trading_date=date(2026, 6, 8),
    )

    assert "fallbacks=无" in result


def test_render_daily_prompt_does_not_leave_placeholder_artifacts(tmp_path):
    template_path = _write_template(
        tmp_path,
        "{{principal}}|{{markets}}|{{primary_data_source}}|"
        "{{fallback_data_sources}}|{{expected_trading_date}}|{{holdings_csv}}",
    )

    result = render_daily_prompt(
        template_path,
        config=_config(),
        holdings=[_holding()],
        expected_trading_date=date(2026, 6, 8),
    )

    assert "{{" not in result
    assert "}}" not in result


# ---------------------------------------------------------------------------
# end-to-end: render + extract round-trip
# ---------------------------------------------------------------------------


def test_rendered_prompt_contains_marker_constants():
    """Sanity-check that MODEL_JSON_BEGIN/END are plain strings usable in a
    prompt template."""
    assert isinstance(MODEL_JSON_BEGIN, str)
    assert isinstance(MODEL_JSON_END, str)
    assert len(MODEL_JSON_BEGIN) > 0
    assert len(MODEL_JSON_END) > 0
