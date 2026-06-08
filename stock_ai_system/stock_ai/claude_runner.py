import csv
import io
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

from stock_ai.models import AppConfig, Holding

MODEL_JSON_BEGIN = "MODEL_JSON_BEGIN"
MODEL_JSON_END = "MODEL_JSON_END"


class ClaudeCommandMissing(RuntimeError):
    """Raised when the claude-deepseek command is not found in PATH."""

    def __init__(self, command: str = "claude-deepseek") -> None:
        self.command = command
        super().__init__(str(self))

    def __str__(self) -> str:
        return (
            f"Command '{self.command}' not found. "
            f"Ensure 'claude-deepseek' is installed and on your PATH."
        )


def extract_model_json(raw: str) -> dict:
    """Extract JSON payload wrapped by MODEL_JSON_BEGIN / MODEL_JSON_END.

    Returns the parsed dict.  Raises ValueError with MODEL_JSON_BEGIN in the
    message when either marker is absent.
    """
    begin_idx = raw.find(MODEL_JSON_BEGIN)
    end_idx = raw.find(MODEL_JSON_END)

    if begin_idx == -1 or end_idx == -1:
        raise ValueError(
            f"Model output must contain {MODEL_JSON_BEGIN} and "
            f"{MODEL_JSON_END} markers wrapping a JSON payload."
        )

    json_start = begin_idx + len(MODEL_JSON_BEGIN)
    json_str = raw[json_start:end_idx].strip()
    json_str = _strip_markdown_fence(json_str)

    return json.loads(json_str)


def _strip_markdown_fence(text: str) -> str:
    lines = text.strip().splitlines()
    if len(lines) >= 2 and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return text


def build_model_json_repair_prompt(raw_text: str) -> str:
    """Build a strict prompt that converts unstructured model output to JSON."""
    return f"""你刚才的输出没有被本地程序解析为合法 JSON。

请把下面的原始输出转换为系统要求的结构化 JSON。

硬性要求：
1. 只输出 {MODEL_JSON_BEGIN} 和 {MODEL_JSON_END} 包裹的 JSON。
2. 不要输出 Markdown 代码围栏。
3. 不要在 JSON 前后添加解释。
4. 不要新增买入建议；只能忠实保留原始输出中的结论、标的、数据日期、风险和理由。
5. 如果原始输出没有买入区间、金额、股数或止损线，对应字段填空字符串。

输出结构必须包含：
- report_date
- summary_label
- data_status
- candidates
- holdings_review
- model_commentary
- raw_payload

原始输出如下：

{raw_text}
"""


def find_claude_command(command: str = "claude-deepseek") -> str:
    """Locate *command* on PATH via ``shutil.which``.

    Returns the absolute path if found; raises ``ClaudeCommandMissing``
    otherwise.
    """
    path = shutil.which(command)
    if path is None:
        raise ClaudeCommandMissing(command)
    return path


def run_claude_prompt(
    prompt: str,
    command: str = "claude-deepseek",
    timeout_seconds: int = 1800,
) -> str:
    """Invoke ``[executable, "-p", prompt]``, capture stdout and return it.

    Raises ``RuntimeError`` when the process exits with a non-zero return
    code (stderr is included in the exception message).
    """
    executable = find_claude_command(command)

    result = subprocess.run(
        [executable, "-p", prompt],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"claude-deepseek exited with code {result.returncode}.\n"
            f"stderr: {result.stderr}"
        )

    return result.stdout


def render_daily_prompt(
    template_path: Path,
    config: AppConfig,
    holdings: list[Holding],
    expected_trading_date: date,
) -> str:
    """Read *template_path* and substitute every ``{{…}}`` placeholder.

    Placeholders replaced:
    * ``{{principal}}``
    * ``{{markets}}``
    * ``{{primary_data_source}}``
    * ``{{fallback_data_sources}}``
    * ``{{expected_trading_date}}``
    * ``{{holdings_csv}}`` — CSV rows with header
      ``symbol,name,market,quantity,cost_price,buy_date,notes``.
    """
    template = template_path.read_text(encoding="utf-8")

    holdings_csv = _holdings_csv(holdings)

    fallback_str = (
        ", ".join(config.fallback_data_sources)
        if config.fallback_data_sources
        else "无"
    )

    template = template.replace("{{principal}}", str(config.principal))
    template = template.replace("{{markets}}", ", ".join(config.markets))
    template = template.replace("{{primary_data_source}}", config.primary_data_source)
    template = template.replace("{{fallback_data_sources}}", fallback_str)
    template = template.replace(
        "{{expected_trading_date}}", expected_trading_date.isoformat()
    )
    template = template.replace("{{holdings_csv}}", holdings_csv)

    return template


def _holdings_csv(holdings: list[Holding]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        ["symbol", "name", "market", "quantity", "cost_price", "buy_date", "notes"]
    )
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
