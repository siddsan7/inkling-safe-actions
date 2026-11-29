"""Append-only cost ledger (one CSV row per run and meter).

Rules (tests/ledger, R-COST-*):
- The ledger file must exist before any spend is recorded.
  A missing ledger is an error, never "$0 spent".
- A run's costs are written once. Writing the same run_id twice is refused.
- Every row is validated on read; a malformed ledger is an error, never skipped.
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from safeact.ledger.prices import PriceTable, cost_usd

COLUMNS: tuple[str, ...] = (
    "run_id",
    "model",
    "meter",
    "tokens",
    "usd_per_mtok",
    "cost_usd",
    "prices_checked",
    "recorded_at",
)


class LedgerError(RuntimeError):
    """The ledger is missing, malformed, or a write would break append-only rules."""


@dataclass(frozen=True)
class LedgerRow:
    run_id: str
    model: str
    meter: str
    tokens: int
    usd_per_mtok: Decimal
    cost_usd: Decimal
    prices_checked: str
    recorded_at: str


def init_ledger(path: Path) -> None:
    if path.exists():
        raise LedgerError(f"{path} already exists; refusing to overwrite a ledger")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerow(COLUMNS)


def _parse_row(raw: dict[str, str], line: int) -> LedgerRow:
    try:
        tokens = int(raw["tokens"])
        price = Decimal(raw["usd_per_mtok"])
        cost = Decimal(raw["cost_usd"])
    except (ValueError, InvalidOperation) as exc:
        raise LedgerError(f"line {line}: unparsable number") from exc
    if tokens < 0 or not price.is_finite() or not cost.is_finite() or cost < 0 or price < 0:
        raise LedgerError(f"line {line}: negative or non-finite value")
    if not raw["run_id"]:
        raise LedgerError(f"line {line}: empty run_id")
    return LedgerRow(
        run_id=raw["run_id"],
        model=raw["model"],
        meter=raw["meter"],
        tokens=tokens,
        usd_per_mtok=price,
        cost_usd=cost,
        prices_checked=raw["prices_checked"],
        recorded_at=raw["recorded_at"],
    )


def read_ledger(path: Path) -> list[LedgerRow]:
    if not path.exists():
        raise LedgerError(f"{path} is missing; run `safeact ledger-init` once, then commit it")
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise LedgerError(f"{path}: header must be {COLUMNS}, got {reader.fieldnames}")
        rows: list[LedgerRow] = []
        for i, raw in enumerate(reader, start=2):
            if None in raw or any(v is None for v in raw.values()):
                raise LedgerError(f"{path}: line {i} has the wrong number of fields")
            rows.append(_parse_row(raw, i))
    return rows


def total_spent(path: Path) -> Decimal:
    return sum((r.cost_usd for r in read_ledger(path)), Decimal(0))


def append_run(
    path: Path,
    *,
    run_id: str,
    model: str,
    tokens: Mapping[str, int],
    table: PriceTable,
    now: datetime,
) -> Decimal:
    """Record one run's costs. Returns the run's total cost."""
    existing = read_ledger(path)
    if any(r.run_id == run_id for r in existing):
        raise LedgerError(f"run {run_id} is already in the ledger; rows are written once")
    total = cost_usd(table, model, tokens)  # validates model, meters and counts before writing
    prices = table.models[model]
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")  # LF on every OS, so hashes match CI
        for meter in sorted(tokens):
            count = tokens[meter]
            writer.writerow(
                (
                    run_id,
                    model,
                    meter,
                    count,
                    prices[meter],
                    cost_usd(table, model, {meter: count}),
                    table.checked,
                    now.isoformat(timespec="seconds"),
                )
            )
    return total


def run_totals(path: Path) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for r in read_ledger(path):
        totals[r.run_id] = totals.get(r.run_id, Decimal(0)) + r.cost_usd
    return totals
