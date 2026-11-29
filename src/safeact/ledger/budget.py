"""Fail-closed budget guard (plan §2.4 and §9).

The guard answers one question before any paid call: does this fit under the cap?
If it cannot answer (no projection, a non-finite number, a broken ledger), the answer is no.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path


class BudgetError(RuntimeError):
    """A paid run was refused, or the budget configuration is invalid."""


@dataclass(frozen=True)
class Budget:
    cap_usd: Decimal
    reserve_usd: Decimal


def _money(value: object, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal | str | int | float):
        raise BudgetError(f"{name} must be a number, got {value!r}")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise BudgetError(f"{name} is not a number: {value!r}") from exc
    if not amount.is_finite() or amount < 0:
        raise BudgetError(f"{name} must be finite and non-negative, got {amount}")
    return amount


def load_budget(path: Path) -> Budget:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    cap = _money(raw.get("cap_usd"), "cap_usd")
    reserve = _money(raw.get("reserve_usd"), "reserve_usd")
    if reserve >= cap:
        raise BudgetError("reserve_usd must be smaller than cap_usd")
    return Budget(cap_usd=cap, reserve_usd=reserve)


def headroom(budget: Budget, *, spent: Decimal, committed: Decimal) -> Decimal:
    """Money still available for new work after spend, committed lines and the reserve."""
    spent = _money(spent, "spent")
    committed = _money(committed, "committed")
    return budget.cap_usd - spent - committed - budget.reserve_usd


def authorize(
    budget: Budget, *, spent: Decimal, committed: Decimal, projected: Decimal | None
) -> Decimal:
    """Return the headroom left after this run, or raise BudgetError if the run must not start."""
    if projected is None:
        raise BudgetError("no cost projection for this run; refusing (fail closed)")
    projected = _money(projected, "projected")
    left = headroom(budget, spent=spent, committed=committed) - projected
    if left < 0:
        raise BudgetError(
            f"refused: spent {spent} + committed {committed} + projected {projected}"
            f" + reserve {budget.reserve_usd} exceeds cap {budget.cap_usd}"
        )
    return left


def max_rl_steps(
    budget: Budget, *, spent: Decimal, committed: Decimal, cost_per_step: Decimal
) -> int:
    """Plan §9 cut rule: steps = floor((cap - spent - committed - reserve) / cost per step)."""
    cost_per_step = _money(cost_per_step, "cost_per_step")
    if cost_per_step == 0:
        raise BudgetError("cost_per_step must be measured and positive")
    left = headroom(budget, spent=spent, committed=committed)
    return max(0, int(left // cost_per_step))
