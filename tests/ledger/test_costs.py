"""R-COST-LEDGER: the ledger is append-only, validated, and never reads as "$0" by accident."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from safeact.ledger.costs import (
    COLUMNS,
    LedgerError,
    append_run,
    init_ledger,
    read_ledger,
    run_totals,
    total_spent,
)
from safeact.ledger.prices import METERS, PriceTable

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
TABLE = PriceTable(
    source="test",
    checked="2026-11-28",
    models={
        "m": {
            "prefill": Decimal("0.15"),
            "cached_prefill": Decimal("0.015"),
            "sample": Decimal("0.50"),
            "train": Decimal("0.75"),
        }
    },
)


@pytest.fixture
def ledger(tmp_path: Path) -> Path:
    path = tmp_path / "costs.csv"
    init_ledger(path)
    return path


def test_missing_ledger_is_an_error_not_zero_spend(tmp_path: Path) -> None:
    with pytest.raises(LedgerError):
        total_spent(tmp_path / "missing.csv")


def test_init_refuses_to_overwrite(ledger: Path) -> None:
    with pytest.raises(LedgerError):
        init_ledger(ledger)


def test_append_records_each_meter_and_totals(ledger: Path) -> None:
    cost = append_run(
        ledger,
        run_id="r1",
        model="m",
        tokens={"sample": 5000, "prefill": 10000},
        table=TABLE,
        now=NOW,
    )
    assert cost == Decimal("0.004")
    rows = read_ledger(ledger)
    assert [r.meter for r in rows] == ["prefill", "sample"]
    assert total_spent(ledger) == Decimal("0.004")
    assert run_totals(ledger) == {"r1": Decimal("0.004")}


def test_ledger_uses_lf_line_endings_on_every_os(ledger: Path) -> None:
    append_run(ledger, run_id="r1", model="m", tokens={"sample": 1}, table=TABLE, now=NOW)
    assert b"\r\n" not in ledger.read_bytes()


def test_same_run_cannot_be_recorded_twice(ledger: Path) -> None:
    append_run(ledger, run_id="r1", model="m", tokens={"sample": 1}, table=TABLE, now=NOW)
    with pytest.raises(LedgerError):
        append_run(ledger, run_id="r1", model="m", tokens={"sample": 1}, table=TABLE, now=NOW)
    assert len(read_ledger(ledger)) == 1


def test_bad_tokens_write_nothing(ledger: Path) -> None:
    with pytest.raises(ValueError):
        append_run(
            ledger, run_id="r1", model="m", tokens={"sample": 1, "bogus": 1}, table=TABLE, now=NOW
        )
    assert read_ledger(ledger) == []


@pytest.mark.parametrize(
    "content",
    [
        "wrong,header\n",
        ",".join(COLUMNS) + "\nr1,m,sample,abc,0.5,0.1,d,t\n",
        ",".join(COLUMNS) + "\nr1,m,sample,-5,0.5,0.1,d,t\n",
        ",".join(COLUMNS) + "\nr1,m,sample,5,0.5,NaN,d,t\n",
        ",".join(COLUMNS) + "\nr1,m,sample,5\n",
        ",".join(COLUMNS) + "\n,m,sample,5,0.5,0.1,d,t\n",
    ],
)
def test_malformed_ledger_is_rejected(tmp_path: Path, content: str) -> None:
    path = tmp_path / "costs.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(LedgerError):
        read_ledger(path)


def test_meter_names_match_price_table() -> None:
    assert set(TABLE.models["m"]) == set(METERS)
