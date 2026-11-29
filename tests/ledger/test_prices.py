"""R-COST-PRICE: price table loading and cost arithmetic."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from safeact.ledger.prices import METERS, PriceError, PriceTable, cost_usd, load_prices

REPO = Path(__file__).resolve().parents[2]
MINI = "thinkingmachines/Inkling-2-Mini"


def table(**prices: str) -> PriceTable:
    meters = {m: Decimal(prices.get(m, "0")) for m in METERS}
    return PriceTable(source="test", checked="2026-11-28", models={"m": meters})


def write(tmp_path: Path, data: object) -> Path:
    p = tmp_path / "prices.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_committed_price_table_matches_plan() -> None:
    """The committed table must carry the prices the plan's budget was computed from."""
    t = load_prices(REPO / "ledger" / "prices.json")
    assert t.models[MINI] == {
        "prefill": Decimal("0.15"),
        "cached_prefill": Decimal("0.015"),
        "sample": Decimal("0.50"),
        "train": Decimal("0.75"),
    }
    assert all(v == 0 for v in t.models[f"{MINI}:peft:65536:free"].values())


def test_one_eval_episode_costs_four_tenths_of_a_cent() -> None:
    """Plan §9 assumption: 5k sampled + 10k uncached input tokens = $0.004."""
    t = load_prices(REPO / "ledger" / "prices.json")
    assert cost_usd(t, MINI, {"sample": 5000, "prefill": 10000}) == Decimal("0.004")


@pytest.mark.parametrize(
    "bad",
    [
        {"source": "s", "checked": "d"},
        {"source": "s", "checked": "d", "models": {}},
        {"source": "s", "checked": "d", "models": {"m": {"prefill": 1}}},
        {"source": "s", "checked": "d", "models": {"m": dict.fromkeys(METERS, -1)}},
        {"source": "s", "checked": "d", "models": {"m": dict.fromkeys(METERS, "NaN")}},
        {"source": "s", "checked": "d", "models": {"m": dict.fromkeys(METERS, True)}},
    ],
)
def test_malformed_tables_are_rejected(tmp_path: Path, bad: object) -> None:
    with pytest.raises(PriceError):
        load_prices(write(tmp_path, bad))


def test_unknown_model_or_meter_raises_instead_of_guessing() -> None:
    t = table(sample="1")
    with pytest.raises(PriceError):
        cost_usd(t, "other", {"sample": 1})
    with pytest.raises(PriceError):
        cost_usd(t, "m", {"output": 1})


@pytest.mark.parametrize("count", [-1, 1.5, True])
def test_bad_token_counts_raise(count: object) -> None:
    with pytest.raises(PriceError):
        cost_usd(table(sample="1"), "m", {"sample": count})  # type: ignore[dict-item]


@given(
    a=st.integers(min_value=0, max_value=10**9),
    b=st.integers(min_value=0, max_value=10**9),
    meter=st.sampled_from(METERS),
)
def test_cost_is_exactly_additive(a: int, b: int, meter: str) -> None:
    """Splitting a run's tokens across rows never changes the total (no float drift)."""
    t = table(prefill="0.15", cached_prefill="0.015", sample="0.50", train="0.75")
    assert cost_usd(t, "m", {meter: a + b}) == cost_usd(t, "m", {meter: a}) + cost_usd(
        t, "m", {meter: b}
    )
