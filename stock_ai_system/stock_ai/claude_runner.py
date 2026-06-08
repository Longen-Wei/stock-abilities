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

    return json.loads(json_str)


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
