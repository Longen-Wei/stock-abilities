import json
from dataclasses import dataclass
from pathlib import Path

import openpyxl

from stock_ai.models import ModelOutput, QualityResult


@dataclass(frozen=True)
class ReportPaths:
    report_dir: Path
    summary_md: Path
    report_xlsx: Path


def write_reports(
    root: Path,
    output: ModelOutput,
    quality: QualityResult,
    raw_text: str,
) -> ReportPaths:
    date_str = output.report_date.isoformat()
    report_dir = root / "reports" / date_str
    report_dir.mkdir(parents=True, exist_ok=True)

    summary_md = report_dir / "summary.md"
    report_xlsx = report_dir / "report.xlsx"

    _write_summary_md(summary_md, output, quality)
    _write_report_xlsx(report_xlsx, output, quality, raw_text)

    return ReportPaths(
        report_dir=report_dir,
        summary_md=summary_md,
        report_xlsx=report_xlsx,
    )


def _write_summary_md(
    path: Path,
    output: ModelOutput,
    quality: QualityResult,
) -> None:
    lines = [
        f"# 每日分析报告",
        "",
        f"**报告日期**：{output.report_date.isoformat()}",
        f"**总结判断**：{output.summary_label}",
        f"**质量状态**：{quality.status}",
        f"**数据源**：{output.data_status.source}",
        f"**数据日期**：{output.data_status.data_date.isoformat()}",
        f"**预期交易日**：{output.data_status.expected_trading_date.isoformat()}",
        "",
        f"## 模型评论",
        "",
        output.model_commentary or "(无)",
        "",
        f"## 候选池",
        "",
    ]

    if output.candidates:
        for i, candidate in enumerate(output.candidates, 1):
            lines.append(f"### {i}. {candidate.name} ({candidate.symbol})")
            lines.append(f"- 市场：{candidate.market}")
            lines.append(f"- 操作建议：{candidate.label}")
            if candidate.buy_range_low is not None:
                lines.append(f"- 买入价格下限：{candidate.buy_range_low}")
            if candidate.buy_range_high is not None:
                lines.append(f"- 买入价格上限：{candidate.buy_range_high}")
            if candidate.max_amount is not None:
                lines.append(f"- 最大买入金额：{candidate.max_amount} 元")
            if candidate.suggested_shares is not None:
                lines.append(f"- 建议股数：{candidate.suggested_shares}")
            if candidate.stop_loss is not None:
                lines.append(f"- 止损价：{candidate.stop_loss}")
            if candidate.invalid_condition:
                lines.append(f"- 失效条件：{candidate.invalid_condition}")
            if candidate.rationale:
                lines.append(f"- 理由：{candidate.rationale}")
            if candidate.risk:
                lines.append(f"- 风险：{candidate.risk}")
            lines.append("")
    else:
        lines.append("(无候选标的)")
        lines.append("")

    if output.holdings_review:
        lines.append("## 持仓复核")
        lines.append("")
        for i, holding in enumerate(output.holdings_review, 1):
            lines.append(f"### {i}. {holding.name} ({holding.symbol})")
            lines.append(f"- 市场：{holding.market}")
            lines.append(f"- 操作建议：{holding.label}")
            if holding.rationale:
                lines.append(f"- 理由：{holding.rationale}")
            lines.append("")

    lines.append("## 质检结果")
    lines.append("")
    if quality.checks:
        for check in quality.checks:
            symbol_info = f" ({check.symbol})" if check.symbol else ""
            lines.append(
                f"- [{check.severity}] {check.code}{symbol_info}: {check.message}"
            )
    else:
        lines.append("(所有检查通过)")
    lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def _write_report_xlsx(
    path: Path,
    output: ModelOutput,
    quality: QualityResult,
    raw_text: str,
) -> None:
    wb = openpyxl.Workbook()

    # --- summary sheet ---
    ws_summary = wb.active
    ws_summary.title = "summary"
    ws_summary.cell(row=1, column=1, value="field")
    ws_summary.cell(row=1, column=2, value="value")

    fields = [
        ("report_date", output.report_date.isoformat()),
        ("summary_label", output.summary_label),
        ("quality_status", quality.status),
        ("data_source", output.data_status.source),
        ("data_date", output.data_status.data_date.isoformat()),
        ("expected_trading_date", output.data_status.expected_trading_date.isoformat()),
        ("data_freshness", output.data_status.freshness),
        ("data_note", output.data_status.note or ""),
        ("model_commentary", output.model_commentary),
    ]

    for row_idx, (field_name, value) in enumerate(fields, 2):
        ws_summary.cell(row=row_idx, column=1, value=field_name)
        ws_summary.cell(row=row_idx, column=2, value=value)

    # --- candidates sheet ---
    ws_candidates = wb.create_sheet("candidates")
    headers = [
        "symbol", "name", "market", "label",
        "buy_range_low", "buy_range_high", "max_amount",
        "suggested_shares", "stop_loss",
        "invalid_condition", "rationale", "risk",
    ]
    for col_idx, header in enumerate(headers, 1):
        ws_candidates.cell(row=1, column=col_idx, value=header)

    for row_idx, candidate in enumerate(output.candidates, 2):
        values = [
            candidate.symbol,
            candidate.name,
            candidate.market,
            candidate.label,
            candidate.buy_range_low,
            candidate.buy_range_high,
            candidate.max_amount,
            candidate.suggested_shares,
            candidate.stop_loss,
            candidate.invalid_condition,
            candidate.rationale,
            candidate.risk,
        ]
        for col_idx, value in enumerate(values, 1):
            ws_candidates.cell(row=row_idx, column=col_idx, value=value)

    # --- holdings_review sheet ---
    ws_holdings = wb.create_sheet("holdings_review")
    headers_hr = [
        "symbol", "name", "market", "label",
        "buy_range_low", "buy_range_high", "max_amount",
        "suggested_shares", "stop_loss",
        "invalid_condition", "rationale", "risk",
    ]
    for col_idx, header in enumerate(headers_hr, 1):
        ws_holdings.cell(row=1, column=col_idx, value=header)

    for row_idx, holding in enumerate(output.holdings_review, 2):
        values = [
            holding.symbol,
            holding.name,
            holding.market,
            holding.label,
            holding.buy_range_low,
            holding.buy_range_high,
            holding.max_amount,
            holding.suggested_shares,
            holding.stop_loss,
            holding.invalid_condition,
            holding.rationale,
            holding.risk,
        ]
        for col_idx, value in enumerate(values, 1):
            ws_holdings.cell(row=row_idx, column=col_idx, value=value)

    # --- quality_checks sheet ---
    ws_quality = wb.create_sheet("quality_checks")
    headers_qc = ["code", "severity", "message", "symbol"]
    for col_idx, header in enumerate(headers_qc, 1):
        ws_quality.cell(row=1, column=col_idx, value=header)

    for row_idx, check in enumerate(quality.checks, 2):
        ws_quality.cell(row=row_idx, column=1, value=check.code)
        ws_quality.cell(row=row_idx, column=2, value=check.severity)
        ws_quality.cell(row=row_idx, column=3, value=check.message)
        ws_quality.cell(row=row_idx, column=4, value=check.symbol)

    # --- model_raw sheet ---
    ws_raw = wb.create_sheet("model_raw")
    ws_raw.cell(row=1, column=1, value="raw_text")
    ws_raw.cell(row=1, column=2, value=raw_text)
    ws_raw.cell(row=2, column=1, value="raw_payload")
    ws_raw.cell(row=2, column=2, value=json.dumps(output.raw_payload, ensure_ascii=False, indent=2))

    wb.save(str(path))
