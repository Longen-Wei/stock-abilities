import tempfile
from datetime import date
from pathlib import Path

import openpyxl

from stock_ai.models import (
    Candidate,
    DataStatus,
    ModelOutput,
    QualityCheck,
    QualityResult,
)
from stock_ai.reports import write_reports


def test_write_reports():
    output = ModelOutput(
        report_date=date(2026, 6, 8),
        summary_label="空仓等待",
        data_status=DataStatus(
            source="tushare",
            data_date=date(2026, 6, 8),
            expected_trading_date=date(2026, 6, 8),
            freshness="fresh",
        ),
        candidates=[
            Candidate(
                symbol="510300",
                name="沪深300ETF",
                market="A_ETF",
                label="买入",
                buy_range_low=3.50,
                buy_range_high=3.80,
                max_amount=3000.0,
                suggested_shares=200,
                stop_loss=3.30,
                invalid_condition="跌破3.30",
                rationale="低估修复",
                risk="跟踪误差",
            ),
        ],
        holdings_review=[
            Candidate(
                symbol="600000",
                name="浦发银行",
                market="A_SHARE",
                label="持有",
                rationale="继续持有",
            ),
        ],
        model_commentary="市场处于震荡期，等待明确信号。",
        raw_payload={"note": "test"},
    )
    quality = QualityResult(
        status="pass",
        checks=[
            QualityCheck(
                code="data_freshness_ok",
                severity="info",
                message="数据新鲜度正常",
            ),
        ],
    )
    raw_text = "raw model output text"

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        result = write_reports(root, output, quality, raw_text)

        # Assert files exist
        assert result.summary_md.exists()
        assert result.report_xlsx.exists()
        assert result.report_dir == root / "reports" / "2026-06-08"
        assert result.summary_md == result.report_dir / "summary.md"
        assert result.report_xlsx == result.report_dir / "report.xlsx"

        # Assert markdown content
        md_text = result.summary_md.read_text(encoding="utf-8")
        assert "空仓等待" in md_text
        assert "2026-06-08" in md_text

        # Assert workbook sheetnames
        wb = openpyxl.load_workbook(str(result.report_xlsx))
        assert wb.sheetnames == [
            "summary",
            "candidates",
            "holdings_review",
            "quality_checks",
            "model_raw",
        ]

        # Assert summary A2 = report_date
        ws_summary = wb["summary"]
        assert ws_summary["A1"].value == "field"
        assert ws_summary["B1"].value == "value"
        assert ws_summary["A2"].value == "report_date"

        # Assert candidates A2 = 510300
        ws_candidates = wb["candidates"]
        assert ws_candidates["A2"].value == "510300"

        ws_quality = wb["quality_checks"]
        assert ws_quality["A2"].value == "data_freshness_ok"
