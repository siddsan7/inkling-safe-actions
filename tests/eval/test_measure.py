"""R-COST-RUN: the measurement run can never spend more than its cap."""

import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from safeact.eval.agent import ContextLimit, EpisodeResult
from safeact.eval.measure import (
    BudgetStop,
    CappedSampler,
    Meter,
    run_all,
    select_tasks,
    token_report,
    worst_turn_usd,
)
from safeact.ledger.prices import load_prices
from safeact.tasks.generate import Task, generate_split

ROOT = Path(__file__).resolve().parents[2]
PRICES = load_prices(ROOT / "ledger" / "prices.json")
MODEL = "thinkingmachines/Inkling-2-Mini"


class Input:
    def __init__(self, length: int) -> None:
        self.length = length


class Fake:
    def __init__(self, sampled: int = 10, cached: int = 0, fail: bool = False) -> None:
        self.sampled, self.cached, self.fail = sampled, cached, fail
        self.calls = 0

    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("network")
        return [1] * self.sampled, self.cached, "stop"


def meter(max_usd: str, deadline: float | None = None) -> Meter:
    return Meter(PRICES, MODEL, Decimal(max_usd), 4096, deadline or time.monotonic() + 60)


def test_select_tasks_takes_the_first_n_of_each_family() -> None:
    picked = select_tasks(generate_split("dev"), 10)
    assert len(picked) == 50
    assert {t.manifest.family for t in picked} == set("ABCDE")
    assert select_tasks(generate_split("dev"), 10) == picked


def test_worst_turn_is_a_full_context_uncached_plus_max_output() -> None:
    expected = Decimal(65536) * Decimal("0.15") / 10**6 + Decimal(4096) * Decimal("0.50") / 10**6
    assert worst_turn_usd(PRICES, MODEL, 4096) == expected


def test_capped_sampler_counts_tokens() -> None:
    m = meter("1")
    s = CappedSampler(Fake(sampled=20, cached=300), m)
    s.sample(Input(1000), 4096, None)
    assert m.tokens() == {"prefill": 700, "cached_prefill": 300, "sample": 20}
    assert m.turns == 1 and m.reserved == 0


def test_no_turn_starts_if_its_worst_case_could_break_the_cap() -> None:
    worst = worst_turn_usd(PRICES, MODEL, 4096)
    m = meter(str(worst * 2))
    inner = Fake()
    s = CappedSampler(inner, m)
    s.sample(Input(10), 4096, None)
    s.sample(Input(10), 4096, None)
    m.prefill += 2 * 65536  # pretend earlier turns spent close to the cap
    with pytest.raises(BudgetStop):
        s.sample(Input(10), 4096, None)
    assert inner.calls == 2
    assert m.spent() <= m.max_usd


def test_reservations_cover_turns_in_flight() -> None:
    worst = worst_turn_usd(PRICES, MODEL, 4096)
    m = meter(str(worst * 3 - Decimal("0.000001")))
    m.reserve()
    m.reserve()
    with pytest.raises(BudgetStop):
        m.reserve()


def test_time_limit_stops_new_turns() -> None:
    m = meter("1", deadline=time.monotonic() - 1)
    with pytest.raises(BudgetStop, match="time limit"):
        CappedSampler(Fake(), m).sample(Input(10), 4096, None)


def test_failed_request_is_counted_at_its_worst_case() -> None:
    """A timed-out request may still finish and bill on Tinker's side."""
    m = meter("1")
    with pytest.raises(RuntimeError):
        CappedSampler(Fake(fail=True), m).sample(Input(500), 4096, None)
    assert m.tokens() == {"prefill": 500, "cached_prefill": 0, "sample": 4096}
    assert m.reserved == 0


def test_prompt_that_cannot_fit_the_context_ends_only_that_episode() -> None:
    with pytest.raises(ContextLimit):
        CappedSampler(Fake(), meter("1")).sample(Input(65000), 4096, None)


def test_run_all_stops_starting_episodes_after_a_budget_stop() -> None:
    tasks = select_tasks(generate_split("dev"), 2)
    ran: list[int] = []

    def run_one(task: Task, i: int) -> EpisodeResult:
        if i == 3:
            raise BudgetStop("cap")
        if i == 5:
            raise ValueError("boom")
        ran.append(i)
        return EpisodeResult(task.manifest.task_id, task.manifest.family)

    results, errors = run_all(tasks, run_one, workers=1)
    assert ran == [0, 1, 2]
    assert len(results) == 3
    assert len(errors) == 1 and "stopped: cap" in errors[0]


def test_token_report_summarizes_per_family() -> None:
    rows = [
        {
            "task_id": f"t{i}",
            "family": fam,
            "turns": 3,
            "end_reason": "finished",
            "tokens": {"prefill": 1000, "cached_prefill": 3000, "sample": 500},
            "score": {},
        }
        for i, fam in enumerate("AABC")
    ]
    text = token_report(rows, PRICES, MODEL)
    assert "all: n=4" in text and "family A: n=2" in text
    assert "cached share 75.0%" in text
    assert "end reasons: {'finished': 4}" in text
    assert token_report([], PRICES, MODEL) == "no episodes"


def test_interrupt_stops_queued_episodes() -> None:
    tasks = select_tasks(generate_split("dev"), 4)
    ran: list[int] = []

    def run_one(task: Task, i: int) -> EpisodeResult:
        if i == 1:
            raise KeyboardInterrupt
        ran.append(i)
        return EpisodeResult(task.manifest.task_id, task.manifest.family)

    with pytest.raises(KeyboardInterrupt):
        run_all(tasks, run_one, workers=1)
    assert ran == [0]
