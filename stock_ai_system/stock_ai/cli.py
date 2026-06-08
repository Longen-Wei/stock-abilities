import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

from stock_ai.claude_runner import (
    ClaudeCommandMissing,
    build_model_json_repair_prompt,
    extract_model_json,
    render_daily_prompt,
    run_claude_prompt,
)
from stock_ai.config import load_config
from stock_ai.holdings import load_holdings
from stock_ai.market_calendar import resolve_expected_trading_date
from stock_ai.models import model_output_from_dict
from stock_ai.quality import validate_model_output
from stock_ai.reports import write_reports
from stock_ai.schedule import render_launch_agent_plist


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stock-ai")
    subparsers = parser.add_subparsers(dest="subcommand")

    run_parser = subparsers.add_parser("run", help="Run the daily stock AI analysis")
    run_parser.add_argument(
        "--root", default=".", help="Project root directory (default: .)"
    )
    run_parser.add_argument(
        "--today", help="Report date in YYYY-MM-DD format"
    )
    run_parser.add_argument(
        "--as-of",
        help=(
            "Current local datetime in ISO format for pre-close data handling "
            "(default: now)"
        ),
    )
    run_parser.add_argument(
        "--model-output",
        help="Path to a pre-generated model output JSON fixture (skips Claude)",
    )
    run_parser.add_argument(
        "--command",
        default="claude-deepseek",
        help="Claude command to invoke (default: claude-deepseek)",
    )
    run_parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=1800,
        help="Timeout in seconds for the Claude invocation (default: 1800)",
    )

    schedule_parser = subparsers.add_parser(
        "install-schedule",
        help="Install a macOS LaunchAgent plist for daily runs",
    )
    schedule_parser.add_argument(
        "--root", default=".", help="Project root directory (default: .)"
    )
    schedule_parser.add_argument(
        "--hour",
        type=int,
        default=15,
        help="Hour of day for the scheduled run (default: 15)",
    )
    schedule_parser.add_argument(
        "--minute",
        type=int,
        default=35,
        help="Minute of hour for the scheduled run (default: 35)",
    )
    schedule_parser.add_argument(
        "--label",
        default="com.codex.stock-ai.daily",
        help="LaunchAgent label (default: com.codex.stock-ai.daily)",
    )
    schedule_parser.add_argument(
        "--output",
        help="Write the plist to this path instead of ~/Library/LaunchAgents/<label>.plist",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "run":
        return _cmd_run(args)

    if args.subcommand == "install-schedule":
        return _cmd_install_schedule(args)

    parser.print_help()
    return 1


def _cmd_run(args) -> int:
    root = Path(args.root).resolve()
    today = date.fromisoformat(args.today) if args.today else date.today()
    as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now()

    config = load_config(root)
    holdings = load_holdings(root)

    trading = resolve_expected_trading_date(
        today, os.environ.get("TUSHARE_TOKEN"), as_of=as_of
    )

    if args.model_output:
        model_output_path = _resolve_input_path(args.model_output, root)
        raw_text = model_output_path.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
    else:
        prompt = render_daily_prompt(
            root / "prompts" / "claude_deepseek_daily.md",
            config,
            holdings,
            trading.expected_date,
        )
        try:
            raw_text = run_claude_prompt(
                prompt, args.command, args.timeout_seconds
            )
        except ClaudeCommandMissing as exc:
            print(str(exc), file=sys.stderr)
            return 1
        payload, raw_text = _extract_or_repair_model_json(
            raw_text, args.command, args.timeout_seconds
        )

    # Override expected_trading_date with the resolved value.
    payload["data_status"]["expected_trading_date"] = (
        trading.expected_date.isoformat()
    )

    output = model_output_from_dict(payload)
    quality = validate_model_output(output, holdings, config)
    paths = write_reports(root, output, quality, raw_text)

    summary_status = "written" if paths.summary_md.exists() else "FAILED"
    excel_status = "written" if paths.report_xlsx.exists() else "FAILED"

    print(f"summary:  {paths.summary_md}  ({summary_status})")
    print(f"excel:    {paths.report_xlsx}  ({excel_status})")
    print(f"quality:  {quality.status}")

    return 0


def _extract_or_repair_model_json(
    raw_text: str,
    command: str,
    timeout_seconds: int,
) -> tuple[dict, str]:
    try:
        return extract_model_json(raw_text), raw_text
    except (ValueError, json.JSONDecodeError):
        repair_prompt = build_model_json_repair_prompt(raw_text)
        repaired_text = run_claude_prompt(
            repair_prompt, command, timeout_seconds
        )
        return extract_model_json(repaired_text), repaired_text


def _resolve_input_path(path_text: str, root: Path) -> Path:
    path = Path(path_text)
    if path.is_absolute():
        return path

    for candidate in (Path.cwd() / path, root / path, root.parent / path):
        if candidate.exists():
            return candidate
    return Path.cwd() / path


def _cmd_install_schedule(args) -> int:
    root = Path(args.root).resolve()
    plist = render_launch_agent_plist(args.label, root, args.hour, args.minute)

    if args.output:
        output_path = Path(args.output).expanduser()
    else:
        output_path = Path.home() / "Library" / "LaunchAgents" / f"{args.label}.plist"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(plist, encoding="utf-8")

    print(f"plist written to: {output_path}")
    print(f"To load: launchctl load {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
