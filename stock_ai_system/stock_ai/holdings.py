import csv
from datetime import date
from pathlib import Path

from stock_ai.models import Holding


REQUIRED_COLUMNS = [
    "symbol",
    "name",
    "market",
    "quantity",
    "cost_price",
    "buy_date",
    "notes",
]


def load_holdings(root: Path) -> list[Holding]:
    holdings_path = root / "data" / "holdings.csv"
    with holdings_path.open(newline="", encoding="utf-8") as holdings_file:
        reader = csv.reader(holdings_file)
        header = next(reader, None)
        if header != REQUIRED_COLUMNS:
            raise ValueError(
                "holdings.csv header must be: " + ",".join(REQUIRED_COLUMNS)
            )

        holdings = []
        for row_number, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) != len(REQUIRED_COLUMNS):
                raise ValueError(f"holdings.csv row {row_number} is malformed")
            if not row[0].strip():
                continue
            holdings.append(
                Holding(
                    symbol=row[0],
                    name=row[1],
                    market=row[2],
                    quantity=int(row[3]),
                    cost_price=float(row[4]),
                    buy_date=date.fromisoformat(row[5]),
                    notes=row[6],
                )
            )

    return holdings
