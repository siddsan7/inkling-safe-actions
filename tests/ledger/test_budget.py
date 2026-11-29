"""R-COST-GUARD: the budget guard refuses anything it cannot prove fits under the cap."""

from decimal import Decimal
from pathlib import Path

import pytest

from safeact.ledger.budget import (
    Budget,
    BudgetError,
    authorize,
    headroom,
    load_budget,
    max_rl_steps,
)

REPO = Path(__file__).resolve().parents[2]
B = Budget(cap_usd=Decimal(100), reserve_usd=Decimal(15))
D = Decimal


def test_committed_budget_is_100_cap_15_reserve() -> None:
    assert load_budget(REPO / "config" / "budget.toml") == B


def test_run_that_fits_is_authorized_and_returns_what_is_left() -> None:
    assert authorize(B, spent=D(10), committed=D(50), projected=D(20)) == D(5)


def test_run_that_would_break_the_cap_is_refused() -> None:
    with pytest.raises(BudgetError):
        authorize(B, spent=D(10), committed=D(50), projected=D("25.01"))


@pytest.mark.parametrize("projected", [None, D("NaN"), D("Infinity"), D(-1)])
def test_unknown_or_invalid_projection_is_refused(projected: Decimal | None) -> None:
    with pytest.raises(BudgetError):
        authorize(B, spent=D(0), committed=D(0), projected=projected)


@pytest.mark.parametrize("spent", [D("NaN"), D(-1)])
def test_invalid_spend_is_refused(spent: Decimal) -> None:
    with pytest.raises(BudgetError):
        authorize(B, spent=spent, committed=D(0), projected=D(1))


def test_plan_cut_rule_examples() -> None:
    """Plan §9: ~$66 fixed lines leave ~21 steps at $0.896; ~$51 leave ~44 steps at $0.758."""
    assert max_rl_steps(B, spent=D(0), committed=D("66.16"), cost_per_step=D("0.896")) == 21
    assert max_rl_steps(B, spent=D(0), committed=D("50.95"), cost_per_step=D("0.758")) == 44


def test_no_headroom_means_zero_steps_not_negative() -> None:
    assert max_rl_steps(B, spent=D(90), committed=D(0), cost_per_step=D(1)) == 0
    assert headroom(B, spent=D(90), committed=D(0)) == D(-5)


def test_unmeasured_step_cost_is_refused() -> None:
    with pytest.raises(BudgetError):
        max_rl_steps(B, spent=D(0), committed=D(0), cost_per_step=D(0))


@pytest.mark.parametrize(
    "toml",
    ['cap_usd = "100"', 'cap_usd = "100"\nreserve_usd = "100"', 'cap_usd = "x"\nreserve_usd = "1"'],
)
def test_bad_budget_config_is_rejected(tmp_path: Path, toml: str) -> None:
    p = tmp_path / "budget.toml"
    p.write_text(toml, encoding="utf-8")
    with pytest.raises(BudgetError):
        load_budget(p)
